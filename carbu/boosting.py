"""Arbres de décision boostés (même principe que XGBoost), en NumPy seul. Perte de Huber."""
from __future__ import annotations

import numpy as np


class Boosting:
    def __init__(self, arbres=150, profondeur=3, pas=0.05, feuille=80, classes=32, delta=1.0, l2=20.0):
        self.arbres, self.profondeur, self.pas, self.feuille = arbres, profondeur, pas, feuille
        self.classes, self.delta, self.l2 = classes, delta, l2

    def _coder(self, x):
        return np.stack([np.searchsorted(c, x[:, f]) for f, c in enumerate(self.coupes)], axis=1)

    def apprendre(self, x: np.ndarray, y: np.ndarray) -> "Boosting":
        q = np.linspace(0, 1, self.classes + 1)[1:-1]
        self.coupes = [np.unique(np.quantile(x[:, f], q)) for f in range(x.shape[1])]
        b, (n, nf), nb = self._coder(x), x.shape, self.classes
        base = (b + np.arange(nf) * nb).ravel()
        pred, self.foret = np.zeros(n), []
        for _ in range(self.arbres):
            r = np.clip(y - pred, -self.delta, self.delta)
            noeud, niveaux = np.zeros(n, dtype=int), []
            for d in range(self.profondeur):
                k = 2 ** d
                i = base + np.repeat(noeud, nf) * nf * nb
                g = np.bincount(i, np.repeat(r, nf), k * nf * nb).reshape(k, nf, nb).cumsum(2)
                c = np.bincount(i, minlength=k * nf * nb).reshape(k, nf, nb).cumsum(2)
                gt, ct = g[:, :, -1:], c[:, :, -1:]
                gain = g ** 2 / (c + self.l2) + (gt - g) ** 2 / (ct - c + self.l2) - gt ** 2 / (ct + self.l2)
                gain = np.where((c >= self.feuille) & (ct - c >= self.feuille), gain, 0.0).reshape(k, -1)
                m = gain.argmax(1)
                f, seuil = m // nb, m % nb
                seuil = np.where(gain[np.arange(k), m] > 0, seuil, nb)  # nb : pas de coupe, tout à gauche
                niveaux.append((f, seuil))
                noeud = 2 * noeud + (b[np.arange(n), f[noeud]] > seuil[noeud])
            k = 2 ** self.profondeur
            valeur = self.pas * np.bincount(noeud, r, k) / (np.bincount(noeud, minlength=k) + self.l2)
            self.foret.append((niveaux, valeur))
            pred += valeur[noeud]
        return self

    def prevoir(self, x: np.ndarray) -> np.ndarray:
        b, n, total = self._coder(x), len(x), np.zeros(len(x))
        for niveaux, valeur in self.foret:
            noeud = np.zeros(n, dtype=int)
            for f, seuil in niveaux:
                noeud = 2 * noeud + (b[np.arange(n), f[noeud]] > seuil[noeud])
            total += valeur[noeud]
        return total
