"""Optional HF metadata and dataset parser test. Run as a script after installing viewer-requirements.txt."""
if __name__=="__main__":
    import os,tempfile,json
    from pathlib import Path
    root=Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as cache:
        os.environ.update(HF_HOME=cache,HF_HUB_OFFLINE="1",HF_DATASETS_OFFLINE="1",
                          HF_HUB_DISABLE_TELEMETRY="1",HF_DATASETS_DISABLE_PROGRESS_BARS="1",
                          HF_HUB_DISABLE_IMPLICIT_TOKEN="1",OPENBLAS_NUM_THREADS="1")
        import pyarrow
        pyarrow.set_cpu_count(1)
        pyarrow.set_io_thread_count(1)
        from huggingface_hub import DatasetCard
        from datasets import get_dataset_config_names,load_dataset
        from lease_data import rows
        stats=json.loads((root/"stats.json").read_text())["counts"]
        card=DatasetCard.load(root/"README.md")
        configs=get_dataset_config_names(str(root))
        assert set(configs)==set(x["config_name"] for x in card.data.configs)
        assert set(configs)==set(k.split("/")[0] for k in stats)
        for name in configs:
            ds=load_dataset(str(root),name=name,cache_dir=cache)
            assert set(ds)==set(k.split("/")[1] for k in stats if k.startswith(name+"/"))
            for part,table in ds.items():
                assert len(table)==stats[name+"/"+part]
                assert table.to_list()==list(rows(name,part))
                print(name,part,len(table))
        print("All config names, partitions, row counts and decoded values matched.")
