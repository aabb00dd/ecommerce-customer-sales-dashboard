from datetime import date

import pyarrow.parquet as pq
import pytest

from olist_pipeline import bronze
from olist_pipeline.replay import replay


def test_bronze_preserves_input_and_blocks_replacement(snapshot, tmp_path):
    lake = tmp_path / "lake"
    batch = date(2018, 2, 1)
    first = bronze.land(snapshot, lake, batch, require_full=True)
    assert first == bronze.land(snapshot, lake, batch, require_full=True)
    records = pq.read_table(
        lake / "bronze" / str(batch) / "geolocation.parquet"
    ).to_pylist()
    assert records[0]["geolocation_city"] == " SÃO   Paulo "
    assert records[0]["_source_row"] == 1
    assert records[0]["_ingested_at"].utcoffset().total_seconds() == 0
    with (snapshot / "olist_geolocation_dataset.csv").open("a") as stream:
        stream.write("1,-23,-46,test,SP\n")
    with pytest.raises(ValueError, match="different source content"):
        bronze.land(snapshot, lake, batch)


def test_failed_landing_is_unpublished(snapshot, tmp_path):
    batch = date(2018, 2, 1)
    source = snapshot / "olist_orders_dataset.csv"
    with source.open("a") as stream:
        stream.write("broken,record\n")
    with pytest.raises(ValueError, match="field count"):
        bronze.land(snapshot, tmp_path / "lake", batch)
    assert not list((tmp_path / "lake" / "bronze").iterdir())
    source.unlink()
    with pytest.raises(ValueError, match="all nine"):
        bronze.land(snapshot, tmp_path / "lake", batch, require_full=True)


def test_replay_prepares_bootstrap_and_dated_reviews(snapshot, tmp_path):
    inbox = tmp_path / "inbox"
    counts = replay(snapshot, inbox, date(2018, 1, 9), date(2018, 1, 15))
    assert counts["2018-01-10"] >= 3
    assert counts["2018-01-12"] >= 1
    assert (inbox / "2018-01-09" / "_READY").is_file()
    assert (inbox / "2018-01-10" / "olist_order_reviews_dataset.csv").is_file()
    assert (
        "review1,1"
        in (inbox / "2018-01-10" / "olist_order_reviews_dataset.csv").read_text()
    )
    assert (
        "2018-02-02"
        not in (inbox / "2018-01-09" / "olist_orders_dataset.csv").read_text()
    )
    with pytest.raises(FileExistsError):
        replay(snapshot, inbox, date(2018, 1, 9), date(2018, 1, 15))
