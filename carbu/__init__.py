"""Données, modèles et évaluation de carbu-bench."""
import os

# Un seul thread de calcul matriciel : nos matrices sont petites, et le
# multithread d'OpenBLAS les rend environ 300 fois plus lentes. À fixer avant NumPy.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
