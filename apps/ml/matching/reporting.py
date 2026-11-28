"""Create the benchmark report and seven figures from measured results."""

from collections.abc import Callable
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from apps.ml.artifacts import atomic_path, read_json, write_text
from apps.ml.settings import PipelineError

from .config import CUTOFFS, METHODS
from .data import Dataset
from .evaluation import METRICS, MIB

LABELS = {
    "skill": "Skill",
    "tfidf": "TF-IDF berbobot",
    "word": "Word n-gram",
    "char": "Character n-gram",
    "rrf": "RRF",
}
COLORS = dict(zip(METHODS, ("#186956", "#5541bb", "#2766a3", "#ae5d20", "#aa3557"), strict=True))
NAMES = {"recall": "Recall", "hit_rate": "Hit rate", "mrr": "MRR", "map": "MAP", "ndcg": "nDCG"}


def metric(results, method, name, k):
    return results[method]["metrics"][str(k)]["macro"][name]


def metrics_section(phase: dict) -> list[str]:
    results = phase["models"]
    baseline = results["skill"]
    lines = [
        f"## {phase['split'].capitalize()}",
        "",
        f"Dievaluasi {baseline['evaluated_jobs']:,} lowongan"
        f" dalam {baseline['job_groups']} kelompok.",
        f"Pool per lowongan {baseline['candidates_per_job']:,} CV dengan "
        f"{baseline['known_positive_pairs']:,} pasangan positif tercatat untuk partisi ini.",
        "",
    ]
    for name in METRICS:
        headings = " | ".join(f"{NAMES[name]}@{k}" for k in CUTOFFS)
        lines.extend([f"| Metode | {headings} |", "| --- | ---: | ---: | ---: | ---: | ---: |"])
        for method in METHODS:
            values = " | ".join(f"{metric(results, method, name, k):.4f}" for k in CUTOFFS)
            lines.append(f"| {LABELS[method]} | {values} |")
        lines.append("")
    lines.extend(
        [
            "| Metode | Positif ditemukan @5/@10/@20/@50/@100 | Pooled Recall@20 |",
            "| --- | --- | ---: |",
        ]
    )
    for method in METHODS:
        metrics = results[method]["metrics"]
        matches = " / ".join(str(metrics[str(k)]["positives_retrieved"]) for k in CUTOFFS)
        lines.append(f"| {LABELS[method]} | {matches} | {metrics['20']['pooled_recall']:.4f} |")
    return [*lines, ""]


def grid_section(validation: dict) -> list[str]:
    lines = [
        "## Variasi konfigurasi pada validasi",
        "",
        "Pilihan memakai macro Recall@20, kemudian MRR@20 dan urutan YAML. TF-IDF berbobot, "
        "bobot skill, dan konstanta RRF ditetapkan dari awal.",
        "",
        "| Analyzer | N-gram | Vocabulary | Recall@20 | MRR@20 | Fit (s) | Terpilih |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for method in ("word", "char"):
        for candidate in validation[f"{method}_grid"]:
            lower, upper = candidate["variant"]["ngrams"]
            stats = candidate["metrics"]["20"]["macro"]
            label = "Ya" if candidate["selected"] else ""
            lines.append(
                f"| {LABELS[method]} | {lower}–{upper} | {candidate['features']:,} | "
                f"{stats['recall']:.4f} | {stats['mrr']:.4f} | "
                f"{candidate['fit']['seconds']:.3f} | {label} |"
            )
    return [*lines, ""]


def interval(bounds) -> str:
    return f"[{bounds[0]:.4f}, {bounds[1]:.4f}]"


def bootstrap_section(test: dict) -> list[str]:
    boot = test["bootstrap"]
    lines = [
        "## Ketidakpastian test",
        "",
        f"Bootstrap berpasangan memakai {boot['samples']:,} resample pada {boot['groups']} "
        "kelompok deskripsi. Setiap resample menarik kelompok dengan penggantian dan "
        "macro-average dihitung atas semua lowongan dalam kelompok yang ditarik.",
        "",
        "| Metode | CI 95% Recall@20 | CI 95% MRR@20 |",
        "| --- | --- | --- |",
    ]
    for name in METHODS:
        lines.append(
            f"| {LABELS[name]} | {interval(boot['ci']['recall@20'][name])} | "
            f"{interval(boot['ci']['mrr@20'][name])} |"
        )
    lines.extend(["", "| Selisih berpasangan | CI Recall@20 | CI MRR@20 |", "| --- | --- | --- |"])
    for tag, scores in boot["paired"]["recall@20"].items():
        lines.append(
            f"| {tag.replace('_minus_', ' − ')} | {interval(scores)} | "
            f"{interval(boot['paired']['mrr@20'][tag])} |"
        )
    return [
        *lines,
        "",
        "Interval mencerminkan kelompok sintetis yang tersedia. "
        "Hasil di luar dataset dan koreksi perbandingan berganda belum diukur.",
        "",
    ]


def resources_section(test: dict) -> list[str]:
    lines = [
        "## Waktu dan memori CPU",
        "",
        "| Metode | Persiapan indeks (s) | Skor dan sort (s) | Evaluasi (s) |"
        " CSR kandidat (MiB) | Peak RSS sampel (MiB) | Kenaikan peak RSS (MiB) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name in METHODS:
        row = test["models"][name]["runtime"]
        query = row["query"]
        lines.append(
            f"| {LABELS[name]} | {row['prepare_index']['seconds']:.3f} | "
            f"{row['scoring_and_sorting_seconds']:.3f} | {query['seconds']:.3f} | "
            f"{row['retained_csr_bytes'] / MIB:.2f} | "
            f"{query['rss_peak_sampled_bytes'] / MIB:.1f} | "
            f"{query['rss_peak_delta_bytes'] / MIB:.1f} |"
        )
    runtime = test["models"]["rrf"]["runtime"]
    return [
        *lines,
        "",
        f"Maksimum {runtime['batch_size']} lowongan per batch menghasilkan satu matriks skor "
        f"{runtime['peak_single_score_matrix_bytes'] / MIB:.2f} MiB. RSS disampel setiap 5 ms "
        "dan mencakup semua indeks serta data yang masih berada di proses. Ukuran CSR "
        "mengukur buffer kandidat yang dipakai tiap metode. RRF memakai kembali CSR skill "
        "dan TF-IDF serta mengalokasikan peringkat sementara.",
        "",
    ]


def build_report(data: Dataset, validation: dict, test: dict, frozen: dict, figure_links) -> str:
    train = frozen["training_corpus"]
    results = test["models"]
    leader = max(METHODS, key=lambda method: metric(results, method, "recall", 20))
    earliest = max(METHODS, key=lambda method: metric(results, method, "mrr", 20))
    audit = data.audit["source_skill_rule_audit"]
    lines = [
        "# Hasil eksperimen baseline Resume–Job Matching",
        "",
        f"Konfigurasi terkunci `{frozen['freeze_id']}`.",
        f"Vectorizer di-fit pada {train['resume_rows']:,} CV train dan "
        f"{train['job_rows']:,} lowongan train. Pool memuat {len(data.resumes):,} CV sintetis.",
        "Semua metrik memakai positif tercatat. Pasangan unjudged mendapat gain nol untuk "
        "perhitungan MAP/nDCG dan tetap berstatus unjudged.",
        "",
        *grid_section(validation),
        *metrics_section(validation),
        *metrics_section(test),
        *bootstrap_section(test),
        *resources_section(test),
        "## Interpretasi",
        "",
        f"**{LABELS[leader]}** memiliki Recall@20 tertinggi yang teramati pada test "
        f"({metric(results, leader, 'recall', 20):.4f}). **{LABELS[earliest]}** memiliki MRR@20 "
        f"tertinggi ({metric(results, earliest, 'mrr', 20):.4f}).",
        f"Dari {data.audit['exact_positive_pairs']:,} pasangan sumber, "
        f"{audit['below_60_percent']:,} berada di bawah 60% cakupan skill wajib. Overlap skill "
        "sangat berkaitan dengan aturan sumber. Pasangan lain yang memiliki overlap serupa "
        "tetap belum dinilai.",
        "",
        "Ukuran kelompok test, ikatan skor, dan teks sintetis berulang membatasi inferensi.",
        "",
        "## Reload dan visualisasi",
        "",
        f"Top-100 `{test['reload_check']['job_id']}` identik setelah reload pada semua metode.",
        f"SHA-256 ranking `{test['reload_check']['rankings_sha256']}`.",
        "",
        *[f"- [{name}]({path})" for name, path in figure_links],
    ]
    return "\n".join(lines)


def save_figure(path: Path, draw: Callable) -> None:
    with plt.rc_context({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False}):
        figure = draw()
        try:
            with atomic_path(path) as temp:
                figure.savefig(temp, format="png", dpi=144, bbox_inches="tight", facecolor="white")
        finally:
            plt.close(figure)


def chart_models(test):
    fig, ax = plt.subplots(figsize=(9, 4.4))
    vals = [metric(test["models"], name, "recall", 20) for name in METHODS]
    ax.bar(list(LABELS.values()), vals, color=list(COLORS.values()))
    ax.bar_label(ax.containers[0], fmt="%.4f", padding=3)
    ax.set(title="Perbandingan model pada test", ylabel="Macro Recall@20 (proporsi)")
    ax.set_ylim(0, max(vals) * 1.23 or 1)
    return fig


def chart_k(test, name: str, title: str, ylabel: str):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for method in METHODS:
        if name == "count":
            values = [
                test["models"][method]["metrics"][str(k)]["positives_retrieved"] for k in CUTOFFS
            ]
        else:
            values = [metric(test["models"], method, name, k) for k in CUTOFFS]
        ax.plot(CUTOFFS, values, label=LABELS[method], color=COLORS[method], marker="o")
    ax.set(title=title, xlabel="K (jumlah CV teratas)", ylabel=ylabel, xticks=CUTOFFS)
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.24)
    return fig


def chart_coverage(test):
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    for method in METHODS:
        coverage = test["models"][method]["distributions"]["top1_required_coverage"]
        if coverage:
            ax.hist(
                coverage,
                bins=np.linspace(0, 1, 11),
                histtype="step",
                linewidth=1.8,
                label=LABELS[method],
                color=COLORS[method],
            )
    ax.set(
        title="Cakupan skill wajib CV peringkat pertama",
        xlabel="Cakupan skill wajib (proporsi)",
        ylabel="Jumlah lowongan",
    )
    ax.legend(fontsize=8)
    return fig


def chart_scores(test):
    fig, axes = plt.subplots(2, 3, figsize=(10, 6), layout="constrained")
    fig.suptitle("Distribusi skor peringkat pertama pada test")
    for ax, method in zip(axes.flat[:5], METHODS, strict=True):
        scores = test["models"][method]["distributions"]["top1_scores"]
        ax.hist(scores, bins=12, color=COLORS[method])
        ax.set(title=LABELS[method], xlabel="Skor metode", ylabel="Jumlah lowongan")
    axes.flat[-1].axis("off")
    return fig


def chart_runtime(test):
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    times = [test["models"][method]["runtime"]["scoring_and_sorting_seconds"] for method in METHODS]
    ax.barh(list(LABELS.values()), times, color=list(COLORS.values()))
    ax.invert_yaxis()
    ax.bar_label(ax.containers[0], fmt="%.3f s", padding=3)
    ax.set(title="Waktu penskoran dan pengurutan pada test", xlabel="Detik dinding di CPU")
    ax.set_xlim(0, max(times) * 1.28 or 1)
    return fig


FIGURES: dict[str, Callable] = {
    "model_comparison": chart_models,
    "recall_at_k": lambda test: chart_k(test, "recall", "Recall positif tercatat", "Macro recall"),
    "mrr_at_k": lambda test: chart_k(test, "mrr", "MRR positif tercatat", "Macro MRR"),
    "skill_coverage_distribution": chart_coverage,
    "matching_score_distribution": chart_scores,
    "runtime_comparison": chart_runtime,
    "top_k_retrieval": lambda test: chart_k(test, "count", "Temuan positif menurut K", "Pasangan"),
}


def publish_report(
    data: Dataset,
    frozen: dict,
    output: Path,
    report_path: Path,
) -> tuple[Path, list[Path]]:
    from os.path import relpath

    validation = read_json(output / "validation_results.json")
    test = read_json(output / "test_results.json")
    if test.get("freeze_id") != frozen["freeze_id"] or test.get("provenance") != data.provenance:
        raise PipelineError("The test report is stale. Run evaluate --split test.")
    figures = []
    for name, draw in FIGURES.items():
        path = output / "visualizations" / f"{name}.png"
        save_figure(path, lambda draw=draw: draw(test))
        figures.append(path)
    links = [(path.stem, Path(relpath(path, report_path.parent)).as_posix()) for path in figures]
    write_text(report_path, build_report(data, validation, test, frozen, links))
    return report_path, figures
