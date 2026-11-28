from cre.adapters.tracker_node import load_tracker_catalog


def test_read_only_node_adapter_loads_existing_tracker_catalog(tmp_path) -> None:
    (tmp_path / "tracker-core.js").write_text(
        "module.exports = {"
        "SEED_OPPORTUNITIES:[{id:'azureday-poland-2027',name:'AzureDay Poland 2027'}],"
        "SEED_TALKS:["
        "{id:'reliable-agentic-workflows',title:'Reliable',topics:[],audience:[]},"
        "{id:'copilot-to-production',title:'Copilot',topics:[],audience:[]},"
        "{id:'human-loop-multi-agent',title:'Human Loop',topics:[],audience:[]}"
        "]};",
        encoding="utf-8",
    )
    snapshot = load_tracker_catalog(tmp_path)
    assert snapshot.version == 5
    assert len(snapshot.opportunities) == 1
    assert {talk.id for talk in snapshot.talks} == {
        "reliable-agentic-workflows",
        "copilot-to-production",
        "human-loop-multi-agent",
    }
    assert any(item.id == "azureday-poland-2027" for item in snapshot.opportunities)
