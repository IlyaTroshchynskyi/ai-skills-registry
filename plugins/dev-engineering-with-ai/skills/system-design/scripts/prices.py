"""Look up list prices of AWS and Azure in their public price lists, ready for "prices" of design.json.

    prices.py aws-services cloudfront                        codes of AWS services
    prices.py aws AmazonS3 eu-central-1 storage "glacier instant"
    prices.py aws AmazonRDS eu-central-1 db.t4g.micro postgresql single-az
    prices.py aws AWSDataTransfer eu-central-1 DataTransfer-Out-Bytes
    prices.py aws AmazonCloudFront global EU-DataTransfer-Out-Bytes
    prices.py azure-services "front door"                    names of Azure services
    prices.py azure Storage westeurope "hot lrs"
    prices.py azure "Azure Front Door Service" any standard  a service with regions of its own

A few AWS services, CloudFront among them, have one list for the whole world: use the region "global". For
Azure the worldwide rows, such as licences, always come along: look at "region" of each row.
Every word or phrase after the region has to occur in the row. Only the service and the region leave this
computer: the words are matched here.
"""

from __future__ import annotations

import argparse
import codecs
import csv
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from datetime import date
from typing import Any

AWS = "https://pricing.us-east-1.amazonaws.com"
AZURE = "https://prices.azure.com/api/retail/prices"
TIMEOUT_SECONDS = 60
AWS_PREAMBLE_LINES = 5
MAX_AZURE_PAGES = 60
DEFAULT_LIMIT = 15
NEAREST = 5
ANY_REGION = "any"
# The lists of both providers that are read here are in US dollars.
CURRENCY = "$"
# CloudFront and a few others have one price list for the whole world.
AWS_GLOBAL_LIST = "offers/v1.0/aws/{service}/current/index.csv"
AWS_REGION_LIST = "offers/v1.0/aws/{service}/current/{region}/index.csv"


class LookupFailed(Exception):
    pass


def open_address(address: str) -> Any:
    request = urllib.request.Request(address, headers={"User-Agent": "price-lookup"})
    try:
        return urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS)
    except urllib.error.HTTPError as error:
        raise LookupFailed(f"{address} answered {error.code}. Check the service and the region.") from None
    except (urllib.error.URLError, TimeoutError) as error:
        raise LookupFailed(f"{address} cannot be reached: {error}. Take the price from the provider's page.") from None


def squash(text: str) -> str:
    """Letters and digits only: "On Demand", "on-demand" and "ondemand" are the same word."""
    return "".join(character for character in text.casefold() if character.isalnum())


def matches(text: str, words: list[str]) -> bool:
    squashed = squash(text)
    return all(squash(word) in squashed for word in words)


def list_aws_services(words: list[str]) -> list[str]:
    with open_address(f"{AWS}/offers/v1.0/aws/index.json") as answer:
        return [code for code in json.load(answer)["offers"] if matches(code, words)]


def read_aws_rows(lines: Iterator[str]) -> tuple[str, Iterator[dict[str, str]]]:
    """The list starts with a few lines about itself, the publication date among them."""
    preamble = [next(csv.reader([next(lines)])) for _ in range(AWS_PREAMBLE_LINES)]
    published = next(row[1][:10] for row in preamble if row[0] == "Publication Date")
    return published, csv.DictReader(lines)


def collect_aws_prices(lines: Iterator[str], address: str, words: list[str], seen: list[str]) -> list[dict[str, Any]]:
    """Prices of the rows with all the words. `seen` collects the other rows, to explain an empty result."""
    published, rows = read_aws_rows(lines)
    found: dict[str, dict[str, Any]] = {}
    for row in rows:
        text = " ".join(row.get(field) or "" for field in
                        ("PriceDescription", "usageType", "operation", "Instance Type", "Group", "Product Family"))
        is_reservation = row.get("CapacityStatus") not in (None, "", "Used") or "UnusedBox" in text
        if row["TermType"] != "OnDemand" or is_reservation:
            continue
        if not matches(text, words):
            # The first row is kept in any case: it shows that the list is not empty and only the words are wrong.
            if not seen or any(matches(text, [word]) for word in words):
                seen.append(f"{row['PriceDescription']} ({row.get('usageType', '')})")
            continue
        price = found.setdefault(row["SKU"], {"label": row["PriceDescription"], "unit": row["Unit"],
                                              "currency": CURRENCY, "tiers": [],
                                              "source": address, "date": published, "usage": row.get("usageType", "")})
        limit = None if row["EndingRange"] in ("Inf", "") else float(row["EndingRange"])
        price["tiers"].append([limit, float(row["PricePerUnit"] or 0)])
    for price in found.values():
        price["tiers"].sort(key=lambda tier: float("inf") if tier[0] is None else tier[0])
    return [price for price in found.values() if any(unit_price for _, unit_price in price["tiers"])]


def find_aws_prices(service: str, region: str, words: list[str], seen: list[str]) -> list[dict[str, Any]]:
    path = AWS_GLOBAL_LIST if region == "global" else AWS_REGION_LIST
    address = f"{AWS}/{path.format(service=urllib.parse.quote(service), region=urllib.parse.quote(region))}"
    with open_address(address) as answer:
        return collect_aws_prices(codecs.getreader("utf-8")(answer), address, words, seen)


def build_azure_address(condition: str) -> str:
    return f"{AZURE}?{urllib.parse.urlencode({'$filter': condition}, quote_via=urllib.parse.quote)}"


def read_azure_items(condition: str) -> Iterator[dict[str, Any]]:
    address = build_azure_address(f"{condition} and priceType eq 'Consumption'")
    for _ in range(MAX_AZURE_PAGES):
        with open_address(address) as answer:
            page = json.load(answer)
        yield from page["Items"]
        address = page.get("NextPageLink")
        if not address:
            return
    print(f"Note. Only the first {MAX_AZURE_PAGES} pages were read.", file=sys.stderr)


def quote_azure(text: str) -> str:
    return text.replace("'", "''")


def find_azure_items(service: str, region: str) -> Iterator[dict[str, Any]]:
    """Licences, networks and worldwide services stand under the region "Global" or under none.

    Most regions are written as westeurope, those of network services as people say them: "Zone 1", "Europe".
    """
    condition = f"serviceName eq '{quote_azure(service)}'"
    if region != ANY_REGION:
        names = [f"armRegionName eq '{name}'" for name in
                 dict.fromkeys((quote_azure(region), squash(region), "Global", ""))]
        condition += f" and ({' or '.join(names)})"
    return read_azure_items(condition)


def list_azure_services(words: list[str]) -> list[str]:
    name = quote_azure(" ".join(words).casefold())
    return sorted({item["serviceName"] for item in read_azure_items(f"contains(tolower(serviceName), '{name}')")})


def collect_azure_prices(items: Iterator[dict[str, Any]], words: list[str]) -> list[dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for item in items:
        label = f"{item['productName']}, {item['skuName']}, {item['meterName']}"
        if matches(label, words):
            price = found.setdefault(f"{item['meterId']} {item['skuId']}", {
                "label": label, "unit": item["unitOfMeasure"], "currency": CURRENCY, "starts": {},
                "source": build_azure_address(f"meterId eq '{item['meterId']}'"), "date": date.today().isoformat(),
                "region": item["armRegionName"] or "any"})
            price["starts"][item["tierMinimumUnits"]] = item["retailPrice"]
    for price in found.values():
        starts = sorted(price.pop("starts").items())
        limits = [start for start, _ in starts[1:]] + [None]
        price["tiers"] = [[limit, unit_price] for limit, (_, unit_price) in zip(limits, starts, strict=True)]
    return [price for price in found.values() if any(unit_price for _, unit_price in price["tiers"])]


def drop_repeats(prices: list[dict[str, Any]]) -> list[dict[str, Any]]:
    unique = {(price["label"], price.get("region"), str(price["tiers"])): price for price in reversed(prices)}
    return list(reversed(unique.values()))


def print_prices(prices: list[dict[str, Any]], limit: int) -> None:
    prices = drop_repeats(prices)
    for price in prices[:limit]:
        print(json.dumps(price, ensure_ascii=False))
    if len(prices) > limit:
        print(f"Shown {limit} of {len(prices)}: add a word to narrow the search.")


def explain_nothing(source: str, service: str, region: str, words: list[str], rows: list[str]) -> str:
    """Why the search came back empty: a wrong service or region, or only the words."""
    if not rows:
        advice = f"Look up its name: prices.py {source}-services <word>"
        return f"{service} has no prices in {region}. {advice}" + (
            f", or search every region: {ANY_REGION}." if source == "azure" else ", or try the region global.")
    hits = [(sum(matches(row, [word]) for word in words), row) for row in dict.fromkeys(rows)]
    nearest = [row for count, row in sorted(hits, key=lambda hit: -hit[0])[:NEAREST] if count]
    lines = [f"No price of {service} in {region} has all of: {', '.join(words)}."]
    return "\n".join(lines + (["Nearest:", *nearest] if nearest else ["No row has any of these words."]))


def look_up(source: str, service: str, region: str, words: list[str], limit: int) -> int:
    rows: list[str] = []
    if source == "aws":
        prices = find_aws_prices(service, region, words, rows)
    else:
        items = list(find_azure_items(service, region))
        rows += [f"{item['productName']}, {item['skuName']}, {item['meterName']}" for item in items]
        prices = collect_azure_prices(iter(items), words)
        regions = {item["armRegionName"] for item in items}
        if items and region != ANY_REGION and not regions & {region, squash(region)}:
            print(f"Note. {service} has no rows of its own in {region}, only worldwide ones.", file=sys.stderr)
    if prices:
        print_prices(prices, limit)
        return 0
    print(explain_nothing(source, service, region, words, rows), file=sys.stderr)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", choices=("aws-services", "azure-services", "aws", "azure"))
    parser.add_argument("words", nargs="*", help="service, region, then words that the row has to contain")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    arguments = parser.parse_args()
    try:
        if arguments.source.endswith("-services"):
            find = list_aws_services if arguments.source == "aws-services" else list_azure_services
            print("\n".join(find(arguments.words)) or "No service has this in its name: try a shorter word.")
            return 0
        if len(arguments.words) < 2:
            parser.error("name the service and the region")
        service, region, *words = arguments.words
        return look_up(arguments.source, service, region, words, arguments.limit)
    except LookupFailed as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
