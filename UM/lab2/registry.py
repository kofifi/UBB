from dataclasses import dataclass, field

from sklearn.calibration import CalibratedClassifierCV
from sklearn.discriminant_analysis import (
    LinearDiscriminantAnalysis,
    QuadraticDiscriminantAnalysis,
)
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import (
    AdaBoostClassifier,
    BaggingClassifier,
    ExtraTreesClassifier,
    GradientBoostingClassifier,
    HistGradientBoostingClassifier,
    RandomForestClassifier,
    StackingClassifier,
    VotingClassifier,
)
from sklearn.gaussian_process import GaussianProcessClassifier
from sklearn.gaussian_process.kernels import RBF
from sklearn.linear_model import (
    LogisticRegression,
    PassiveAggressiveClassifier,
    Perceptron,
    RidgeClassifier,
    SGDClassifier,
)
from sklearn.multiclass import (
    OneVsOneClassifier,
    OneVsRestClassifier,
    OutputCodeClassifier,
)
from sklearn.naive_bayes import (
    BernoulliNB,
    CategoricalNB,
    ComplementNB,
    GaussianNB,
    MultinomialNB,
)
from sklearn.neighbors import (
    KNeighborsClassifier,
    NearestCentroid,
    RadiusNeighborsClassifier,
)
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import KBinsDiscretizer, MinMaxScaler, StandardScaler
from sklearn.semi_supervised import (
    LabelPropagation,
    LabelSpreading,
    SelfTrainingClassifier,
)
from sklearn.svm import SVC, LinearSVC, NuSVC
from sklearn.tree import DecisionTreeClassifier, ExtraTreeClassifier

SEED = 2026

EXCLUDED = {
    "ClassifierChain": "Zadanie wieloetykietowe; Wine ma jedną etykietę z trzech klas.",
    "MultiOutputClassifier": "Wiele zmiennych docelowych; Wine ma jedną.",
    "FixedThresholdClassifier": "Próg klasyfikacji binarnej; Wine ma trzy klasy.",
    "TunedThresholdClassifierCV": "Optymalizacja progu binarnego; Wine ma trzy klasy.",
    "LogisticRegressionCV": "Wewnętrzny dobór C; reprezentuje go Pipeline + GridSearchCV.",
    "RidgeClassifierCV": "Wewnętrzny dobór alpha; reprezentuje go Pipeline + GridSearchCV.",
}

NOTES = {
    "BernoulliNB": "Cechy binaryzowane po standaryzacji; utrata informacji.",
    "CalibratedClassifierCV": "Kalibracja LinearSVC; Pipeline wewnątrz kalibracji.",
    "CategoricalNB": "Dyskretyzacja w Pipeline.",
    "ComplementNB": "MinMax [0, 1]; wariant dydaktyczny.",
    "DummyClassifier": "Punkt odniesienia.",
    "GaussianProcessClassifier": "Jądro RBF, bez optymalizacji jądra.",
    "LabelPropagation": "Wszystkie etykiety dostępne.",
    "LabelSpreading": "Wszystkie etykiety dostępne.",
    "MLPClassifier": "Solver lbfgs.",
    "MultinomialNB": "MinMax [0, 1]; wariant dydaktyczny.",
    "NuSVC": "Warianty liniowy i RBF.",
    "PassiveAggressiveClassifier": "Przestarzały w 1.8; zachowany dla kompletności.",
    "RadiusNeighborsClassifier": "Brak sąsiadów: najczęstsza klasa treningowa.",
    "SVC": "Jądra liniowe, RBF, wielomianowe i sigmoidalne.",
    "SelfTrainingClassifier": "Brak próbek bez etykiet; redukuje się do modelu bazowego.",
    "StackingClassifier": "Pipeline w modelach bazowych.",
    "VotingClassifier": "Głosowanie twarde i miękkie.",
}


@dataclass
class Config:
    name: str
    estimator: str
    preprocessing: str
    model: object
    grid: dict = field(default_factory=dict)
    rationale: str = ""

    def pipeline(self):
        steps = []
        if self.preprocessing == "StandardScaler":
            steps.append(("preprocess", StandardScaler()))
        elif self.preprocessing == "MinMaxScaler(clip)":
            steps.append(("preprocess", MinMaxScaler(clip=True)))
        elif self.preprocessing == "KBinsDiscretizer":
            steps.append(("preprocess", KBinsDiscretizer(
                n_bins=5, encode="ordinal", strategy="quantile",
                quantile_method="averaged_inverted_cdf")))
        steps.append(("model", self.model))
        return Pipeline(steps)

    @property
    def n_candidates(self):
        count = 1
        for values in self.grid.values():
            count *= len(values)
        return count


def scaled(model):
    return Pipeline([("scale", StandardScaler()), ("model", model)])


def ensemble_members():
    return [
        ("lr", scaled(LogisticRegression(max_iter=5000))),
        ("knn", scaled(KNeighborsClassifier())),
        ("rf", RandomForestClassifier(n_estimators=100, random_state=SEED)),
    ]


def build_configs():
    std = "StandardScaler"
    none = "brak"
    return [
        Config("AdaBoost", "AdaBoostClassifier", none,
               AdaBoostClassifier(random_state=SEED),
               {"model__n_estimators": [50, 100], "model__learning_rate": [0.5, 1.0]},
               "Boosting płytkich drzew; drzewa nie wymagają skalowania."),
        Config("Bagging", "BaggingClassifier", none,
               BaggingClassifier(random_state=SEED),
               {"model__n_estimators": [10, 50], "model__max_samples": [0.7, 1.0]},
               "Uśrednianie drzew uczonych na próbkach bootstrapowych."),
        Config("BernoulliNB", "BernoulliNB", std,
               BernoulliNB(),
               {"model__alpha": [0.1, 1.0, 10.0]},
               "Cechy binaryzowane względem średniej po standaryzacji."),
        Config("CalibratedLinearSVC", "CalibratedClassifierCV", none,
               CalibratedClassifierCV(scaled(LinearSVC(max_iter=10000)), cv=3),
               {"model__method": ["sigmoid", "isotonic"]},
               "Kalibracja prawdopodobieństw LinearSVC; skalowanie wewnątrz kalibracji."),
        Config("CategoricalNB", "CategoricalNB", "KBinsDiscretizer",
               CategoricalNB(min_categories=5),
               {"preprocess__n_bins": [3, 5], "model__alpha": [0.5, 1.0]},
               "Cechy ciągłe zamienione na kategorie kwantylowe w Pipeline."),
        Config("ComplementNB", "ComplementNB", "MinMaxScaler(clip)",
               ComplementNB(),
               {"model__alpha": [0.1, 1.0, 10.0]},
               "Wymaga cech nieujemnych; wariant dydaktyczny."),
        Config("DecisionTree", "DecisionTreeClassifier", none,
               DecisionTreeClassifier(random_state=SEED),
               {"model__max_depth": [2, 4, None], "model__min_samples_leaf": [1, 3]},
               "Pojedyncze drzewo; głębokość ogranicza przeuczenie."),
        Config("Dummy", "DummyClassifier", none,
               DummyClassifier(strategy="most_frequent"),
               {"model__strategy": ["most_frequent"]},
               "Punkt odniesienia: zawsze najczęstsza klasa."),
        Config("ExtraTree", "ExtraTreeClassifier", none,
               ExtraTreeClassifier(random_state=SEED),
               {"model__max_depth": [None, 5], "model__min_samples_leaf": [1, 3]},
               "Pojedyncze drzewo z losowymi podziałami."),
        Config("ExtraTrees", "ExtraTreesClassifier", none,
               ExtraTreesClassifier(n_estimators=200, random_state=SEED),
               {"model__max_depth": [None, 5], "model__min_samples_leaf": [1, 3]},
               "Las drzew z losowymi podziałami."),
        Config("GaussianNB", "GaussianNB", none,
               GaussianNB(),
               {"model__var_smoothing": [1e-9, 1e-6]},
               "Rozkład normalny cech w klasach; niezależny od skali."),
        Config("GaussianProcess", "GaussianProcessClassifier", std,
               GaussianProcessClassifier(kernel=1.0 * RBF(1.0), optimizer=None,
                                         random_state=SEED),
               {"model__kernel": [1.0 * RBF(1.0), 1.0 * RBF(3.0)]},
               "Jądro RBF o stałej długości; bez optymalizacji jądra."),
        Config("GradientBoosting", "GradientBoostingClassifier", none,
               GradientBoostingClassifier(random_state=SEED),
               {"model__n_estimators": [50, 100], "model__learning_rate": [0.05, 0.1]},
               "Boosting gradientowy drzew."),
        Config("HistGradientBoosting", "HistGradientBoostingClassifier", none,
               HistGradientBoostingClassifier(random_state=SEED),
               {"model__learning_rate": [0.05, 0.1], "model__max_depth": [None, 3]},
               "Boosting na histogramach cech."),
        Config("KNeighbors", "KNeighborsClassifier", std,
               KNeighborsClassifier(),
               {"model__n_neighbors": [3, 5, 9], "model__weights": ["uniform", "distance"]},
               "Model odległościowy; skalowanie konieczne."),
        Config("LabelPropagation", "LabelPropagation", std,
               LabelPropagation(gamma=0.5, max_iter=2000),
               {"model__gamma": [0.05, 0.5]},
               "Półnadzorowany przy wszystkich etykietach; gamma dobrana do danych po standaryzacji."),
        Config("LabelSpreading", "LabelSpreading", std,
               LabelSpreading(gamma=0.5, max_iter=100),
               {"model__gamma": [0.05, 0.5]},
               "Półnadzorowany przy wszystkich etykietach; gamma dobrana do danych po standaryzacji."),
        Config("LDA", "LinearDiscriminantAnalysis", std,
               LinearDiscriminantAnalysis(solver="lsqr"),
               {"model__shrinkage": [None, "auto"]},
               "Liniowa analiza dyskryminacyjna z opcjonalnym ściąganiem kowariancji."),
        Config("LinearSVC", "LinearSVC", std,
               LinearSVC(max_iter=10000),
               {"model__C": [0.01, 0.1, 1, 10]},
               "Liniowa SVM."),
        Config("LogisticRegression", "LogisticRegression", std,
               LogisticRegression(max_iter=5000),
               {"model__C": [0.01, 0.1, 1, 10]},
               "Prosty model liniowy; punkt odniesienia wśród modeli liniowych."),
        Config("MLP", "MLPClassifier", std,
               MLPClassifier(solver="lbfgs", max_iter=2000, random_state=SEED),
               {"model__hidden_layer_sizes": [(20,), (50,)], "model__alpha": [1e-4, 0.1]},
               "Sieć neuronowa z jedną warstwą ukrytą; lbfgs dla małego zbioru."),
        Config("MultinomialNB", "MultinomialNB", "MinMaxScaler(clip)",
               MultinomialNB(),
               {"model__alpha": [0.1, 1.0, 10.0]},
               "Wymaga cech nieujemnych; wariant dydaktyczny."),
        Config("NearestCentroid", "NearestCentroid", std,
               NearestCentroid(),
               {"model__shrink_threshold": [None, 0.5]},
               "Klasyfikacja do najbliższego środka klasy."),
        Config("NuSVC-linear", "NuSVC", std,
               NuSVC(kernel="linear"),
               {"model__nu": [0.3, 0.5]},
               "Wariant liniowy NuSVC."),
        Config("NuSVC-rbf", "NuSVC", std,
               NuSVC(kernel="rbf"),
               {"model__nu": [0.3, 0.5]},
               "Wariant RBF NuSVC."),
        Config("OneVsOne", "OneVsOneClassifier", std,
               OneVsOneClassifier(LogisticRegression(max_iter=5000)),
               {"model__estimator__C": [0.1, 1, 10]},
               "Regresja logistyczna w schemacie jeden-na-jeden."),
        Config("OneVsRest", "OneVsRestClassifier", std,
               OneVsRestClassifier(LogisticRegression(max_iter=5000)),
               {"model__estimator__C": [0.1, 1, 10]},
               "Regresja logistyczna w schemacie jeden-przeciw-reszcie."),
        Config("OutputCode", "OutputCodeClassifier", std,
               OutputCodeClassifier(LogisticRegression(max_iter=5000), code_size=2,
                                    random_state=SEED),
               {"model__estimator__C": [0.1, 1, 10]},
               "Kody korekcyjne nad regresją logistyczną."),
        Config("PassiveAggressive", "PassiveAggressiveClassifier", std,
               PassiveAggressiveClassifier(random_state=SEED),
               {"model__C": [0.1, 1.0]},
               "Przestarzały w 1.8; zachowany dla kompletności."),
        Config("Perceptron", "Perceptron", std,
               Perceptron(random_state=SEED),
               {"model__penalty": [None, "l2"]},
               "Najprostszy klasyfikator liniowy."),
        Config("QDA", "QuadraticDiscriminantAnalysis", std,
               QuadraticDiscriminantAnalysis(),
               {"model__reg_param": [0.0, 0.1, 0.5]},
               "Osobna kowariancja dla każdej klasy; regularyzacja dla małej próby."),
        Config("RadiusNeighbors", "RadiusNeighborsClassifier", std,
               RadiusNeighborsClassifier(radius=5.0, outlier_label="most_frequent"),
               {"model__radius": [3.0, 5.0]},
               "Sąsiedzi w promieniu; brak sąsiadów daje najczęstszą klasę."),
        Config("RandomForest", "RandomForestClassifier", none,
               RandomForestClassifier(n_estimators=200, random_state=SEED),
               {"model__max_depth": [None, 5], "model__min_samples_leaf": [1, 3]},
               "Las losowy; drzewa nie wymagają skalowania."),
        Config("Ridge", "RidgeClassifier", std,
               RidgeClassifier(),
               {"model__alpha": [0.1, 1, 10, 100]},
               "Klasyfikator liniowy z regularyzacją L2."),
        Config("SGD", "SGDClassifier", std,
               SGDClassifier(max_iter=2000, random_state=SEED),
               {"model__loss": ["hinge", "log_loss"], "model__alpha": [1e-4, 1e-2]},
               "Model liniowy uczony metodą stochastycznego spadku gradientu."),
        Config("SVC-linear", "SVC", std,
               SVC(kernel="linear"),
               {"model__C": [0.1, 1, 10]},
               "SVM z jądrem liniowym."),
        Config("SVC-rbf", "SVC", std,
               SVC(kernel="rbf"),
               {"model__C": [0.1, 1, 10], "model__gamma": ["scale", 0.01]},
               "SVM z jądrem RBF."),
        Config("SVC-poly", "SVC", std,
               SVC(kernel="poly", degree=3),
               {"model__C": [0.1, 1, 10]},
               "SVM z jądrem wielomianowym stopnia 3."),
        Config("SVC-sigmoid", "SVC", std,
               SVC(kernel="sigmoid"),
               {"model__C": [0.1, 1, 10]},
               "SVM z jądrem sigmoidalnym."),
        Config("SelfTraining", "SelfTrainingClassifier", std,
               SelfTrainingClassifier(LogisticRegression(max_iter=5000)),
               {"model__estimator__C": [0.1, 1, 10]},
               "Demonstracja API; bez próbek nieetykietowanych redukuje się do LR."),
        Config("Stacking", "StackingClassifier", none,
               StackingClassifier(ensemble_members(),
                                  final_estimator=LogisticRegression(max_iter=5000), cv=3),
               {"model__final_estimator__C": [0.1, 1.0]},
               "Stacking LR, KNN i RF; skalowanie wewnątrz modeli bazowych."),
        Config("Voting", "VotingClassifier", none,
               VotingClassifier(ensemble_members(), voting="hard"),
               {"model__voting": ["hard", "soft"]},
               "Głosowanie LR, KNN i RF; skalowanie wewnątrz modeli bazowych."),
    ]
