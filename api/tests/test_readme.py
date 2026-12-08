"""Sjekker at bilder i README.md finnes, slik at demoen ikke viser ødelagte bilder."""
import re
from pathlib import Path

ROT = Path(__file__).resolve().parents[2]
README = (ROT / "README.md").read_text(encoding="utf-8")
# Både markdown-bilder ![alt](sti) og HTML-bilder <img src="sti" ...>
MD_BILDER = re.findall(r"!\[([^\]]*)\]\(([^)\s]+)\)", README)
IMG_TAGGER = re.findall(r"<img\s[^>]*>", README)
BILDER = [sti for _, sti in MD_BILDER] + [re.search(r'src="([^"]+)"', t).group(1) for t in IMG_TAGGER]


def test_readme_har_demo_gifer():
    assert "docs/hent-motpost-eier.gif" in BILDER
    assert "docs/finn-relasjon.gif" in BILDER


def test_bildene_finnes_og_er_gif():
    for sti in BILDER:
        if sti.startswith(("http://", "https://")):
            continue
        fil = ROT / sti
        assert fil.is_file(), f"README viser til {sti}, men filen finnes ikke"
        if sti.endswith(".gif"):
            assert fil.read_bytes()[:6] in (b"GIF87a", b"GIF89a"), f"{sti} er ikke en gyldig GIF"
        assert fil.stat().st_size < 2 * 1024 * 1024, f"{sti} er over 2 MB og blir tung å vise på GitHub"


def test_bildene_har_alt_tekst():
    for alt, sti in MD_BILDER:
        assert alt.strip(), f"{sti} mangler alt-tekst"
    for tagg in IMG_TAGGER:
        alt = re.search(r'alt="([^"]*)"', tagg)
        assert alt and alt.group(1).strip(), f"{tagg} mangler alt-tekst"


def test_demo_gifene_vises_i_fornuftig_storrelse():
    for tagg in IMG_TAGGER:
        if ".gif" in tagg:
            bredde = re.search(r'width="(\d+)"', tagg)
            assert bredde and int(bredde.group(1)) <= 800, f"{tagg} bør ha width ≤ 800 så den ikke fyller hele README"
