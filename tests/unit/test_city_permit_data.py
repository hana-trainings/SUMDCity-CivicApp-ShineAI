"""CITY-302: permit data model and loader."""

import copy

import pytest

from app.services.city import permits
from app.services.seed_data import load_json


def test_every_project_in_the_real_file_loads():
    catalog = permits.load_catalog()
    ids = [p.id for p in catalog.projects]
    assert len(ids) == len(load_json("city/permits.json")["projects"])
    assert {"patio_cover", "water_heater", "adu"} <= set(ids)
    assert catalog.shared.apply_url.startswith("https://")


def test_get_project_and_list_projects():
    assert permits.get_project("shed").name.startswith("Shed")
    assert permits.get_project("not_a_project") is None
    assert len(permits.list_projects()) == len(permits.load_catalog().projects)


def test_bad_permit_required_value_names_the_project():
    data = copy.deepcopy(load_json("city/permits.json"))  # never change the cached dict
    data["projects"][1]["permit_required"] = "maybe"
    with pytest.raises(permits.PermitDataError, match="Project 'shed'.*permit_required"):
        permits.parse_catalog(data)


def test_bad_chip_outcome_is_refused():
    data = copy.deepcopy(load_json("city/permits.json"))
    data["projects"][0]["questions"][0]["chips"]["Not sure"] = "probably"
    with pytest.raises(permits.PermitDataError, match="patio_cover"):
        permits.parse_catalog(data)
