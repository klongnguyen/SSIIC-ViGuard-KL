"""Bảng, biểu đồ và xuất báo cáo từ dự đoán đã lưu; không chạy mô hình."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from benchmark_stats import by_type, compare_family, diagnostics, summarize
from benchmark_session import CONFIG_NAMES

TYPE_LABELS = {"HO_TEN": "Họ tên", "TO_CHUC": "Tổ chức", "DIA_CHI": "Địa chỉ", "SDT": "Số điện thoại",
               "EMAIL": "Email", "CCCD": "CCCD", "CMND": "CMND", "MST": "Mã số thuế", "STK": "Số tài khoản",
               "SO_THE": "Số thẻ", "MA_DU_AN": "Mã dự án", "HO_CHIEU": "Hộ chiếu", "BHXH": "BHXH", "BHYT": "BHYT",
               "BO_SOT": "Bỏ sót", "BAT_THUA": "Bắt thừa"}


def analysis_tables(protocol, predictions):
    import pandas as pd

    summaries = []
    for key, records in predictions.items():
        s = summarize(records, protocol["bootstrap"], protocol["seed"])
        ci = s.pop("ci95")
        summaries.append({"configuration": key, **s,
                          **{f"{metric}_{bound}": vals[bound] for metric, vals in ci.items() for bound in ("low", "high")}})
    type_rows = by_type(predictions["viguard"], protocol["bootstrap"], protocol["seed"])
    for row in type_rows:
        ci = row.pop("ci95")
        row.update({f"recall_{b}": ci.get("recall", {}).get(b) for b in ("low", "high")})
        row["recall_valid_draws"] = ci.get("recall", {}).get("valid_draws", 0)
    comparisons = compare_family(predictions, repetitions=protocol["bootstrap"],
                                 permutations=protocol["permutations"], seed=protocol["seed"])
    matrix, errors = diagnostics(predictions["viguard"])
    timings = [{"configuration": k, "id": r["id"], "n_words": r["n_words"], "elapsed_s": r["elapsed_s"]}
               for k, records in predictions.items() for r in records]
    return {"summary": pd.DataFrame(summaries), "by_type": pd.DataFrame(type_rows),
            "comparisons": pd.DataFrame(comparisons), "confusion": pd.DataFrame(matrix),
            "errors": pd.DataFrame(errors, columns=["id", "error", "gold_type", "pred_type", "gold_text", "pred_text"]),
            "timings": pd.DataFrame(timings)}


def historical_tables(report):
    """Chỉ dùng số đã công bố; không tái tạo dự đoán/p-value từ số gộp."""
    import pandas as pd

    rows = []
    for key, value in report["so_sanh"].items():
        rows.append({"configuration": key, **value["chat"]["tong"],
                     "macro_f2": sum(v["f2"] for v in value["chat"]["theo_loai"].values() if v["dap_an"] > 0)
                     / sum(v["dap_an"] > 0 for v in value["chat"]["theo_loai"].values()),
                     "f2_low": value["ci95_f2_chat"][0], "f2_high": value["ci95_f2_chat"][1],
                     "che_kin": value["bao_mat"]["ti_le_che_kin"],
                     "lo_mot_phan": value["bao_mat"]["ti_le_lo_mot_phan"],
                     "lo_hoan_toan": value["bao_mat"]["ti_le_lo_hoan_toan"],
                     "che_thua": value["bao_mat"]["ti_le_che_thua"]})
    types = [{"type": t, **s, "recall_low": None, "recall_high": None}
             for t, s in report["so_sanh"]["viguard"]["chat"]["theo_loai"].items()]
    return {"summary": pd.DataFrame(rows), "by_type": pd.DataFrame(types),
            "comparisons": pd.DataFrame(), "confusion": pd.DataFrame(), "errors": pd.DataFrame(),
            "timings": pd.DataFrame()}


def save_figure(fig, out_dir, name):
    import matplotlib.pyplot as plt

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_dir / f"{name}.png", dpi=300, bbox_inches="tight")
    fig.savefig(out_dir / f"{name}.svg", bbox_inches="tight")
    plt.show()
    plt.close(fig)


def plot_tables(tables, output_dir, caption):
    import matplotlib.pyplot as plt
    import numpy as np

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                         "axes.spines.right": False, "svg.fonttype": "none"})
    summary = tables["summary"].sort_values("f2")
    fig, ax = plt.subplots(figsize=(9, 4.8))
    for i, (_, row) in enumerate(summary.iterrows()):
        color = "#126E75" if row.configuration == "viguard" else "#8497AD"
        ax.barh(i, row.f2, color=color)
        if np.isfinite(row.f2_low) and np.isfinite(row.f2_high):
            # Đoạn KTC có thể không chứa ước lượng điểm: không dùng errorbar với độ dài âm.
            ax.plot([row.f2_low, row.f2_high], [i, i], color="#172334", linewidth=2)
        ax.text(min(row.f2_high + .015, .96), i, f"{row.f2:.3f}", va="center", fontsize=9)
    ax.set(yticks=range(len(summary)), yticklabels=[CONFIG_NAMES.get(k, k) for k in summary.configuration], xlim=(0, 1), xlabel="F2 khớp chặt (micro)",
           title="B1 · So sánh cấu hình; đoạn: KTC 95% theo tài liệu\n" + caption)
    save_figure(fig, output_dir, "B1_so_sanh_f2")

    fig, ax = plt.subplots(figsize=(9, 4.8))
    left = np.zeros(len(summary))
    for col, name, color in (("che_kin", "Che kín", "#126E75"), ("lo_mot_phan", "Lộ một phần", "#EDB949"),
                             ("lo_hoan_toan", "Lộ hoàn toàn", "#C44B4F")):
        values = summary[col].to_numpy() * 100
        ax.barh(range(len(summary)), values, left=left, label=name, color=color)
        left += values
    ax.set(yticks=range(len(summary)), yticklabels=[CONFIG_NAMES.get(k, k) for k in summary.configuration], xlim=(0, 100), xlabel="% thực thể đáp án",
           title="B4 · Mức độ bảo vệ (không xét loại)\n" + caption)
    ax.legend(loc="lower center", bbox_to_anchor=(.5, -.28), ncol=3)
    save_figure(fig, output_dir, "B4_muc_do_bao_ve")

    types = tables["by_type"].sort_values("recall")
    fig, ax = plt.subplots(figsize=(8, max(4, len(types) * .35)))
    for i, (_, row) in enumerate(types.iterrows()):
        ax.plot(row.recall, i, "o", color="#126E75")
        if row.recall_low is not None and np.isfinite(row.recall_low):
            ax.plot([row.recall_low, row.recall_high], [i, i], color="#126E75")
    ax.set(yticks=range(len(types)), yticklabels=[f"{TYPE_LABELS.get(r.type, r.type)} (n={int(r.dap_an)})" for r in types.itertuples()],
           xlim=(-.02, 1.03), xlabel="Recall khớp chặt", title="B3 · Recall theo loại\n" + caption)
    save_figure(fig, output_dir, "B3_recall_theo_loai")

    comparisons = tables["comparisons"]
    if not comparisons.empty:
        fig, ax = plt.subplots(figsize=(9, max(2.6, 1.6 + .6 * len(comparisons))))
        for i, row in enumerate(comparisons.itertuples()):
            ax.plot([row.ci_low, row.ci_high], [i, i], color="#126E75", linewidth=2)
            ax.plot(row.delta_f2, i, "o", color="#126E75")
        ax.axvline(0, color="#C44B4F", linestyle="--")
        ax.set(yticks=range(len(comparisons)),
               yticklabels=[f"− {CONFIG_NAMES.get(r.comparison, r.comparison)}; p Holm={r.p_holm:.4g}" for r in comparisons.itertuples()],
               xlabel="ΔF2 = ViGuard − đối chứng (KTC 95% cặp)", title="B2 · Chênh lệch trên cùng tài liệu\n" + caption)
        save_figure(fig, output_dir, "B2_delta_f2")

    matrix = tables["confusion"]
    if not matrix.empty:
        pivot = matrix.pivot(index="gold", columns="pred", values="count").fillna(0)
        fig, ax = plt.subplots(figsize=(10, 8))
        im = ax.imshow(pivot.to_numpy(), cmap="Blues", vmin=0)
        ax.set(xticks=range(len(pivot.columns)), xticklabels=[TYPE_LABELS.get(k, k) for k in pivot.columns],
               yticks=range(len(pivot.index)), yticklabels=[TYPE_LABELS.get(k, k) for k in pivot.index],
               xlabel="Loại dự đoán / BO_SOT", ylabel="Loại đáp án / BAT_THUA",
               title="B5 · Ma trận chẩn đoán (ghép giao nhau một-một)\nĐường chéo có thể sai ranh giới; " + caption)
        plt.setp(ax.get_xticklabels(), rotation=55, ha="right")
        for i in range(len(pivot.index)):
            for j in range(len(pivot.columns)):
                if pivot.iloc[i, j]:
                    ax.text(j, i, str(int(pivot.iloc[i, j])), ha="center", va="center", fontsize=8,
                            color="white" if pivot.iloc[i, j] > pivot.to_numpy().max() * .6 else "black")
        fig.colorbar(im, ax=ax, label="Số đoạn")
        save_figure(fig, output_dir, "B5_ma_tran_chan_doan")
    if not tables["errors"].empty:
        values = tables["errors"].error.value_counts()
        fig, ax = plt.subplots(figsize=(8, 3.5))
        ax.barh(values.index, values.values, color="#8497AD")
        ax.set(xlabel="Số lỗi", title="B10 · Lỗi theo chẩn đoán tự động; chưa gán nguyên nhân thủ công\n" + caption)
        save_figure(fig, output_dir, "B10_loi")


def plot_sweep(rows, output_dir, caption):
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 4))
    for key, title in (("f2_chat", "F2"), ("che_kin", "Che kín"), ("che_thua", "Che thừa")):
        ax.plot([r["nguong"] for r in rows], [r[key] for r in rows], marker="o", label=title)
    ax.set(xlabel="Ngưỡng chung (phân tích trên tập phát triển)", ylabel="Tỉ lệ / điểm", ylim=(0, 1), title="B6 · Dò ngưỡng\n" + caption)
    ax.legend()
    save_figure(fig, output_dir, "B6_do_nguong")


def plot_robustness(rows, output_dir, caption):
    import matplotlib.pyplot as plt
    import numpy as np

    fig, ax = plt.subplots(figsize=(8, 4))
    x = np.arange(len(rows))
    ax.bar(x - .18, [r["f2"] for r in rows], width=.36, color="#126E75", label="F2")
    ax.bar(x + .18, [r["che_kin"] for r in rows], width=.36, color="#8497AD", label="Che kín")
    ax.set(xticks=x, xticklabels=[r["condition"] for r in rows], ylim=(0, 1),
           title="B7 · Độ bền; so sánh mô tả\n" + caption)
    ax.legend()
    save_figure(fig, output_dir, "B7_do_ben")


def plot_latency(rows, output_dir, caption):
    import matplotlib.pyplot as plt
    import numpy as np

    x = np.array([r["so_tu"] for r in rows], dtype=float)
    y = np.array([r["thoi_gian_s"] for r in rows], dtype=float)
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.scatter(x, y, color="#126E75")
    if len(set(x)) > 1:
        slope, intercept = np.polyfit(x, y, 1)
        estimated = slope * x + intercept
        denom = ((y - y.mean()) ** 2).sum()
        r2 = 1 - ((y - estimated) ** 2).sum() / denom if denom else float("nan")
        line_x = np.array([x.min(), x.max()])
        ax.plot(line_x, slope * line_x + intercept, color="#8497AD",
                label=f"Mô tả: {1000*slope:.2f} ms/từ; R²={r2:.3f}")
        ax.legend()
    ax.set(xlim=(0, x.max() * 1.05), ylim=(0, max(y) * 1.15), xlabel="Số từ", ylabel="Giây (đã warm-up)",
           title="B8 · Thời gian theo độ dài; không suy luận hiệu năng máy khác\n" + caption)
    save_figure(fig, output_dir, "B8_do_tre")


def export_tables(tables, protocol, output_dir):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        if len(table.columns):
            table.to_csv(output_dir / f"{name}.csv", index=False, encoding="utf-8-sig", quoting=csv.QUOTE_NONNUMERIC)
    def markdown_table(frame, columns):
        if frame.empty:
            return "Chưa có dữ liệu cho phần này."
        columns = [c for c in columns if c in frame.columns]

        def cell(value):
            if isinstance(value, float):
                return f"{value:.4g}"
            return str(value).replace("|", "\\|").replace("\n", " ")

        return "\n".join(["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)] +
                         ["| " + " | ".join(cell(v) for v in row) + " |" for row in frame[columns].itertuples(index=False, name=None)])

    lines = ["# Báo cáo benchmark ViGuard", "", f"Tính hợp lệ: {protocol['validity']}", "",
             f"Số tài liệu: {protocol['n_documents']}; thực thể: {protocol['n_entities']}; thiết bị: {protocol['device']}.",
             "", "## Bảng tổng hợp", "", markdown_table(tables["summary"], [
                 "configuration", "precision", "recall", "f1", "f2", "f2_low", "f2_high", "macro_f2", "che_kin", "lo_hoan_toan", "che_thua"]), "",
             "## Theo loại (ViGuard)", "", markdown_table(tables["by_type"], [
                 "type", "dap_an", "n_docs_support", "precision", "recall", "recall_low", "recall_high", "f2"]), "",
             "## So sánh cặp", "", markdown_table(tables["comparisons"], [
                 "comparison", "delta_f2", "ci_low", "ci_high", "p_two_sided", "p_holm", "n_permutations"]), "",
             "KTC 95% percentile bootstrap theo tài liệu; p hai phía hoán vị cả tài liệu, hiệu chỉnh Holm.",
             "Không dùng p từ tỉ lệ bootstrap Δ≤0. Kết quả trên dữ liệu tự soạn/phát triển chỉ mang tính thăm dò.",
             "p nhỏ không chứng minh tổng quát hóa; p lớn không chứng minh hai hệ thống tương đương.",
             "Loại hiếm: ghi số thực thể, số tài liệu chứa loại đó; không suy kết luận từ 1–3 mẫu.",
             "Macro F2 là trung bình F2 trên các loại có đáp án trong tập, không trọng số; không kèm KTC trong báo cáo này.",
             "Ma trận lỗi dùng phép ghép chẩn đoán, không thay thế chỉ số khớp chặt.",
             "Tập giữ riêng hiện có giới hạn tính độc lập theo eval/giu_rieng/README.md."]
    (output_dir / "bao_cao.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (output_dir / "protocol.json").write_text(json.dumps(protocol, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
