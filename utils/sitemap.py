#!/usr/bin/env python3
import argparse
from collections.abc import Iterator
from itertools import islice
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree as ET

SITE_URL = "https://stigaview.com"
SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"
# At the protocol's URL length limit, this also stays well under 50 MiB.
URLS_PER_SITEMAP = 10_000


def page_urls(output_path: Path) -> Iterator[str]:
    for file_path in sorted(output_path.rglob("*.html")):
        page = file_path.relative_to(output_path)
        if page == Path("404.html") or not file_path.is_file():
            continue
        # Each product's latest subtree is a copy of its versioned pages.
        if page.parts[0] == "products" and page.parts[2:3] == ("latest",):
            continue
        path = page.as_posix()
        if page.name == "index.html":
            path = path.removesuffix("index.html")
        url = f"{SITE_URL}/{quote(path)}"
        if len(url) >= 2048:
            raise ValueError(
                f"Sitemap URL must be shorter than 2,048 characters: {url}"
            )
        yield url


def write_xml(root: ET.Element, path: Path) -> None:
    ET.indent(root)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def write_sitemaps(output_path: Path) -> None:
    urls = page_urls(output_path)
    index = ET.Element("sitemapindex", xmlns=SITEMAP_NAMESPACE)
    sitemap_files = set()
    while batch := list(islice(urls, URLS_PER_SITEMAP)):
        filename = f"sitemap-{len(sitemap_files) + 1}.xml"
        urlset = ET.Element("urlset", xmlns=SITEMAP_NAMESPACE)
        for url in batch:
            entry = ET.SubElement(urlset, "url")
            ET.SubElement(entry, "loc").text = url
        write_xml(urlset, output_path / filename)
        sitemap_files.add(filename)

        entry = ET.SubElement(index, "sitemap")
        ET.SubElement(entry, "loc").text = f"{SITE_URL}/{filename}"

    if not sitemap_files:
        raise ValueError(
            f"No sitemap pages found in {output_path}. Build the site first."
        )
    write_xml(index, output_path / "sitemap.xml")

    for path in output_path.glob("sitemap-*.xml"):
        if (
            path.name not in sitemap_files
            and path.stem.removeprefix("sitemap-").isdecimal()
        ):
            path.unlink()
    (output_path / "sitemap.txt").unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate the XML sitemap index and sitemaps."
    )
    parser.add_argument(
        "output_path", type=Path, help="Directory containing the built site"
    )
    args = parser.parse_args()
    try:
        write_sitemaps(args.output_path)
    except ValueError as error:
        parser.error(str(error))
