"""Reading the public price lists of AWS and Azure from saved answers. No network."""
import importlib.util
import sys

import pytest
from helpers import ROOT

SCRIPT = ROOT / "skills" / "system-design" / "scripts" / "prices.py"
spec = importlib.util.spec_from_file_location("prices", SCRIPT)
prices = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prices)

AWS_LIST = '''"FormatVersion","v1.0"
"Disclaimer","For information, see http://aws.amazon.com"
"Publication Date","2026-12-18T17:53:04Z"
"Version","1"
"OfferCode","AmazonS3"
"SKU","TermType","PriceDescription","StartingRange","EndingRange","Unit","PricePerUnit","usageType","operation"
"A","OnDemand","$0.02 per GB - over 50 TB","51200","Inf","GB-Mo","0.0200000000","EUC1-TimedStorage",""
"A","OnDemand","$0.03 per GB - first 50 TB","0","51200","GB-Mo","0.0300000000","EUC1-TimedStorage",""
"A","Reserved","$0.01 per GB reserved","0","Inf","GB-Mo","0.0100000000","EUC1-TimedStorage",""
"B","OnDemand","$0.005 per 1,000 PUT requests","0","Inf","Requests","0.0000050000","EUC1-Requests-Tier1",""
'''


def test_aws_tiers_are_joined_and_sorted() -> None:
    found = prices.collect_aws_prices(iter(AWS_LIST.splitlines(keepends=True)), "https://x", ["timed storage"], [])

    assert len(found) == 1
    assert found[0]["tiers"] == [[51200.0, 0.03], [None, 0.02]]
    assert (found[0]["date"], found[0]["unit"], found[0]["source"]) == ("2026-12-18", "GB-Mo", "https://x")


@pytest.mark.parametrize(("words", "expected"), [([], 2), (["per gb"], 1), (["PUT", "tier1"], 1), (["per gb", "put"], 0)])
def test_every_word_has_to_occur(words: list[str], expected: int) -> None:
    found = prices.collect_aws_prices(iter(AWS_LIST.splitlines(keepends=True)), "https://x", words, [])

    assert len(found) == expected


def test_azure_starts_of_tiers_become_limits() -> None:
    item = {"productName": "Blob", "skuName": "Hot LRS", "meterName": "Data Stored", "meterId": "m", "skuId": "s",
            "unitOfMeasure": "1 GB/Month", "armRegionName": "Global"}
    items = [{**item, "tierMinimumUnits": start, "retailPrice": price}
             for start, price in ((51200.0, 0.0188), (0.0, 0.0196), (512000.0, 0.018))]

    found = prices.collect_azure_prices(iter(items), ["hot", "stored"])

    assert [price["tiers"] for price in found] == [[[51200.0, 0.0196], [512000.0, 0.0188], [None, 0.018]]]
    assert found[0]["region"] == "Global" and "meterId" in found[0]["source"]
    assert prices.collect_azure_prices(iter(items), ["cool"]) == []


def test_free_rows_and_repeats_are_left_out(capsys) -> None:
    price = {"label": "Storage", "region": "any", "tiers": [[None, 0.1]]}

    prices.print_prices([price, dict(price), {**price, "region": "Global"}], 10)

    assert len(capsys.readouterr().out.splitlines()) == 2


def test_azure_licences_of_the_whole_world_come_along(monkeypatch) -> None:
    conditions = []
    monkeypatch.setattr(prices, "read_azure_items", lambda condition: conditions.append(condition) or iter(()))

    prices.find_azure_items("SQL Database", "westeurope")
    prices.find_azure_items("O'Service", "any")

    assert "armRegionName eq 'Global' or armRegionName eq ''" in conditions[0]
    assert conditions[1] == "serviceName eq 'O''Service'"


def make_azure_item(region: str) -> dict:
    return {"productName": "Plan", "skuName": "Standard", "meterName": "Hours", "meterId": region, "skuId": "s",
            "unitOfMeasure": "1 Hour", "armRegionName": region, "tierMinimumUnits": 0.0, "retailPrice": 0.1}


def test_azure_region_may_be_written_as_people_say_it(monkeypatch, capsys) -> None:
    conditions = []
    monkeypatch.setattr(prices, "read_azure_items", lambda condition: conditions.append(condition) or iter(
        [make_azure_item("westeurope"), make_azure_item("Global")]))

    found = prices.look_up("azure", "SQL Database", "West Europe", [], 5)
    prices.look_up("azure", "Azure Front Door Service", "Zone 1", [], 5)

    assert found == 0 and "armRegionName eq 'westeurope'" in conditions[0]
    assert "armRegionName eq 'Zone 1'" in conditions[1]
    note = "Note. Azure Front Door Service has no rows of its own in Zone 1, only worldwide ones."
    assert capsys.readouterr().err.splitlines() == [note]


def test_prices_name_their_currency() -> None:
    aws = prices.collect_aws_prices(iter(AWS_LIST.splitlines(keepends=True)), "https://x", [], [])
    azure = prices.collect_azure_prices(iter([make_azure_item("westeurope")]), [])

    assert {price["currency"] for price in aws + azure} == {"$"}


def test_wrong_word_is_not_a_missing_service() -> None:
    seen = []
    prices.collect_aws_prices(iter(AWS_LIST.splitlines(keepends=True)), "https://x", ["zzzz"], seen)

    message = prices.explain_nothing("aws", "AmazonS3", "eu-central-1", ["zzzz"], seen)

    assert len(seen) == 1 and "No row has any of these words." in message


def test_empty_search_says_what_was_wrong() -> None:
    wrong_name = prices.explain_nothing("azure", "Front Door", "westeurope", ["x"], [])
    wrong_word = prices.explain_nothing("aws", "AmazonS3", "eu-central-1", ["storage", "zzz"], ["S3 storage", "PUT"])

    assert "azure-services" in wrong_name and "any" in wrong_name
    assert "has all of: storage, zzz" in wrong_word and "Nearest:\nS3 storage" in wrong_word


def test_only_service_and_region_are_sent(monkeypatch, capsys) -> None:
    addresses = []

    def refuse(address: str):
        addresses.append(address)
        raise prices.LookupFailed("no network")

    monkeypatch.setattr(prices, "open_address", refuse)
    for source in ("aws", "azure"):
        monkeypatch.setattr(sys, "argv", ["prices.py", source, "Storage", "westeurope", "secret project"])
        assert prices.main() == 1

    assert len(addresses) == 2 and not any("secret" in address for address in addresses)
    assert "no network" in capsys.readouterr().err
