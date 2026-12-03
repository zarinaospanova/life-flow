"""Turn forecast_cells.py (# %% cells) into an executed .ipynb with real outputs."""
import sys, io, json, base64, contextlib, os, re
src, out_nb, workdir = sys.argv[1:4]
text = open(src).read()
parts = re.split(r"^# %%(.*)$", text, flags=re.M)
cells = []
i = 1
while i < len(parts):
    tag, body = parts[i], parts[i + 1].strip("\n"); i += 2
    if "[markdown]" in tag:
        md = "\n".join(l[2:] if l.startswith("# ") else l.lstrip("#") for l in body.splitlines())
        cells.append({"cell_type": "markdown", "metadata": {}, "source": md})
    else:
        cells.append({"cell_type": "code", "metadata": {}, "source": body, "outputs": [], "execution_count": None})
os.chdir(workdir)
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
ns = {}; n = 0
for c in cells:
    if c["cell_type"] != "code": continue
    n += 1; c["execution_count"] = n
    buf = io.StringIO(); shown = []
    plt.show = lambda *a, **k: shown.append(plt.gcf())
    lines = c["source"].rstrip().splitlines()
    last = lines[-1] if lines else ""
    with contextlib.redirect_stdout(buf):
        if last and not last.startswith((" ", "#")) and re.match(r"^[\w\.\[\]\(\)\"']+$", last.strip()):
            exec("\n".join(lines[:-1]), ns); val = eval(last, ns)
            if val is not None: print(val.to_string() if hasattr(val, "to_string") else val)
        else:
            exec(c["source"], ns)
    if buf.getvalue():
        c["outputs"].append({"output_type": "stream", "name": "stdout", "text": buf.getvalue()})
    for f in shown:
        b = io.BytesIO(); f.savefig(b, format="png", dpi=90); plt.close(f)
        c["outputs"].append({"output_type": "display_data", "metadata": {}, "data": {"image/png": base64.b64encode(b.getvalue()).decode(), "text/plain": "<Figure>"}})
    print(f"--- cell {n} ---\n" + buf.getvalue())
for c in cells:
    c["source"] = [l + "\n" for l in c["source"].split("\n")]
nb = {"cells": cells, "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}, "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
json.dump(nb, open(out_nb, "w"), indent=1)
json.dump({k: ns[k] for k in []}, open(os.devnull, "w"))
# export results for the prototype
exp = {"mae_day": ns["mae"], "mae_week": ns["mae_week"], "improve_pct": ns["improve"], "improve_week_pct": ns["improve_week"],
       "test_days": [d.strftime("%Y-%m-%d") for d in ns["test"].index], "test_actual": ns["test"].y.tolist(), "test_pred": [round(float(x), 2) for x in ns["pred"]],
       "forecast_days": [d.strftime("%Y-%m-%d") for d in ns["fc"].index], "forecast_total": [round(float(x), 2) for x in ns["fc"]],
       "plan": ns["plan"].reset_index().rename(columns={"index": "blood_group"}).to_dict(orient="records"),
       "importance": ns["imp"].to_dict()}
json.dump(exp, open("forecast_results.json", "w"), default=float)
