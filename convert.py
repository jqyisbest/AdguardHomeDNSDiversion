import os
from pathlib import Path

EXCLUDED_CONF_FILES = {"bogus-nxdomain.china.conf"}


def parse_upstreams(cn_dns_raw: str, the_dns_raw: str) -> tuple[str, list[str]]:
    cn_upstreams = cn_dns_raw.split()
    default_upstreams = [line.strip() for line in the_dns_raw.splitlines() if line.strip()]

    if not cn_upstreams or not default_upstreams:
        raise ValueError("CN_DNS and THE_DNS environment variables must both be set and non-empty")

    if any(len(line.split()) != 1 for line in default_upstreams):
        raise ValueError("THE_DNS must contain one DNS server per line without spaces")

    return " ".join(cn_upstreams), default_upstreams


def convert_conf_to_txt(conf_file: Path, txt_file: Path, cn_dns: str) -> None:
    with (
        conf_file.open("r", encoding="utf-8") as conf,
        txt_file.open("w", encoding="utf-8", newline="\n") as txt,
    ):
        for line_no, raw_line in enumerate(conf, 1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if not line.startswith("server=/") or line.count("/") < 2:
                raise ValueError(f"{conf_file.name}:{line_no}: invalid dnsmasq rule: {line}")
            domain = line.split("/", 2)[1].strip()
            if not domain:
                raise ValueError(f"{conf_file.name}:{line_no}: empty domain in rule: {line}")
            txt.write(f"[/{domain}/]{cn_dns}\n")


def convert_all(root_dir: Path, cn_dns_raw: str, the_dns_raw: str) -> list[Path]:
    cn_dns, default_upstreams = parse_upstreams(cn_dns_raw, the_dns_raw)

    converted_dir = root_dir / "converted"
    converted_dir.mkdir(exist_ok=True)

    conf_files = sorted(
        p for p in root_dir.glob("*china.conf")
        if p.is_file() and p.name not in EXCLUDED_CONF_FILES
    )
    if not conf_files:
        raise ValueError(f"No *china.conf domain list files found in {root_dir}")

    output_files: list[Path] = []
    for conf_file in conf_files:
        txt_file = converted_dir / f"{conf_file.name}.txt"
        convert_conf_to_txt(conf_file, txt_file, cn_dns)
        output_files.append(txt_file)

    expected_names = {p.name for p in output_files}
    for stale_file in sorted(converted_dir.glob("*conf.txt")):
        if stale_file.is_file() and stale_file.name not in expected_names:
            stale_file.unlink()

    combined_file = converted_dir / "FAK-DNS.txt"
    with combined_file.open("w", encoding="utf-8", newline="\n") as fak_dns:
        fak_dns.write("\n".join(default_upstreams) + "\n")
        for txt_file in output_files:
            fak_dns.write(txt_file.read_text(encoding="utf-8"))

    return output_files


def main() -> None:
    convert_all(
        root_dir=Path.cwd(),
        cn_dns_raw=os.environ.get("CN_DNS", ""),
        the_dns_raw=os.environ.get("THE_DNS", ""),
    )


if __name__ == "__main__":
    main()
