import argparse
import copy

import pandas as pd

from common.reporting import write_table
from config import add_config_argument, load_config
from r3d18.evaluate import runs_root
from r3d18.train import train_run


def main():
    parser = add_config_argument(argparse.ArgumentParser())
    args = parser.parse_args()
    cfg = load_config(args.config)
    settings = cfg["r3d18"]
    results = []
    for window in settings["grid_search"]["windows"]:
        variant = copy.deepcopy(cfg)
        variant["r3d18"]["windows"].update(window)
        prefix = f"{settings['outputs']['run_prefix']}_w{window['window_sec']:g}_s{window['stride_frac']:g}"
        print(f"\ngrid search: window {window['window_sec']}s, stride fraction {window['stride_frac']}")
        summary = train_run(variant, prefix)
        results.append({**window, "val_spec_at_sens": summary["val_spec_at_sens"], "val_auc": summary["val_auc"],
                        "best_epoch": summary["best_epoch"], "run_dir": str(summary["run_dir"])})
    table = pd.DataFrame(results).sort_values("val_spec_at_sens", ascending=False)
    target = runs_root(cfg) / settings["outputs"]["grid_results_file"]
    write_table(table, target)
    print(table.to_string(index=False))
    print(f"results saved to {target}")


if __name__ == "__main__":
    main()
