"""NLP preprocessing, keyword extraction, entity recognition, and extractive analysis."""

from __future__ import annotations

import logging
import re
from collections import Counter
from typing import Any, Dict, List, Optional, Set, Tuple

from utils.helpers import NOT_STATED, dedupe_preserve_order, truncate_text

logger = logging.getLogger("researchpilot.nlp")

# Lightweight built-in stopword set so NLP never fails even without NLTK downloads
BUILTIN_STOPWORDS: Set[str] = {
    "a", "an", "the", "and", "or", "but", "if", "while", "with", "without", "for", "from",
    "to", "of", "in", "on", "at", "by", "as", "is", "are", "was", "were", "be", "been",
    "being", "have", "has", "had", "do", "does", "did", "can", "could", "will", "would",
    "shall", "should", "may", "might", "must", "this", "that", "these", "those", "it",
    "its", "we", "our", "us", "they", "their", "them", "he", "she", "his", "her", "which",
    "who", "whom", "whose", "what", "when", "where", "why", "how", "all", "any", "both",
    "each", "few", "more", "most", "other", "some", "such", "no", "nor", "not", "only",
    "own", "same", "so", "than", "too", "very", "also", "into", "over", "after", "before",
    "between", "under", "again", "further", "then", "once", "here", "there", "about",
    "above", "below", "up", "down", "out", "off", "through", "during", "using", "used",
    "use", "based", "proposed", "paper", "study", "work", "results", "result", "method",
    "methods", "approach", "model", "models", "data", "table", "fig", "figure", "et", "al",
    "however", "therefore", "thus", "moreover", "furthermore", "show", "shows", "shown",
    "present", "presents", "presented", "evaluate", "evaluated", "evaluation", "can",
    "respectively", "section", "two", "one", "three", "first", "second", "new", "well",
}

# Curated academic lexicons for reliable rule-based entity extraction
KNOWN_ALGORITHMS: List[Tuple[str, str]] = [
    ("Transformer", r"\btransformers?\b"),
    ("BERT", r"\bbert\b"),
    ("RoBERTa", r"\broberta\b"),
    ("GPT", r"\bgpt(?:-[234o]+)?\b"),
    ("Llama", r"\bllama(?:[\s\-]?[23])?\b"),
    ("T5", r"\bt5\b"),
    ("Vision Transformer (ViT)", r"\b(?:vision transformer|vit)\b"),
    ("CNN", r"\b(?:convolutional neural networks?|cnns?)\b"),
    ("RNN", r"\b(?:recurrent neural networks?|rnns?)\b"),
    ("LSTM", r"\blstm\b"),
    ("BiLSTM", r"\bbilstm\b"),
    ("GRU", r"\bgru\b"),
    ("ResNet", r"\bresnet(?:-\d+)?\b"),
    ("VGG", r"\bvgg(?:-?\d+)?\b"),
    ("DenseNet", r"\bdensenet(?:-\d+)?\b"),
    ("EfficientNet", r"\befficientnet\b"),
    ("U-Net", r"\bu-?net\b"),
    ("YOLO", r"\byolo(?:v\d+)?\b"),
    ("GAN", r"\b(?:generative adversarial networks?|gans?)\b"),
    ("Diffusion Model", r"\bdiffusion models?\b"),
    ("Autoencoder", r"\bautoencoders?\b"),
    ("VAE", r"\b(?:variational autoencoder|vae)\b"),
    ("Random Forest", r"\brandom forests?\b"),
    ("XGBoost", r"\bxgboost\b"),
    ("LightGBM", r"\blightgbm\b"),
    ("CatBoost", r"\bcatboost\b"),
    ("Decision Tree", r"\bdecision trees?\b"),
    ("Gradient Boosting", r"\bgradient boosting\b"),
    ("SVM", r"\b(?:support vector machines?|svm)\b"),
    ("KNN", r"\b(?:k-?nearest neighbors?|knn)\b"),
    ("Logistic Regression", r"\blogistic regression\b"),
    ("Linear Regression", r"\blinear regression\b"),
    ("Naive Bayes", r"\bnaive bayes\b"),
    ("K-Means", r"\bk-?means\b"),
    ("DBSCAN", r"\bdbscan\b"),
    ("PCA", r"\bpca\b"),
    ("Graph Neural Network (GNN)", r"\b(?:graph neural networks?|gnns?|gcn|gat)\b"),
    ("Reinforcement Learning", r"\breinforcement learning\b"),
    ("PPO", r"\bppo\b"),
    ("DQN", r"\bdqn\b"),
    ("BM25", r"\bbm25\b"),
    ("RAG", r"\b(?:retrieval-augmented generation|rag)\b"),
    ("Attention Mechanism", r"\b(?:self-?attention|multi-?head attention)\b"),
    ("Transfer Learning", r"\btransfer learning\b"),
    ("Federated Learning", r"\bfederated learning\b"),
    ("AdaBoost", r"\badaboost\b"),
    ("MLP", r"\b(?:multi-?layer perceptron|mlp)\b"),
]

KNOWN_DATASETS: List[Tuple[str, str]] = [
    ("ImageNet", r"\bimagenet\b"),
    ("CIFAR-10", r"\bcifar-?10\b"),
    ("CIFAR-100", r"\bcifar-?100\b"),
    ("MNIST", r"\bmnist\b"),
    ("Fashion-MNIST", r"\bfashion-?mnist\b"),
    ("COCO", r"\b(?:ms-?)?coco\b"),
    ("Pascal VOC", r"\bpascal\s*voc\b"),
    ("GLUE", r"\bglue\b"),
    ("SQuAD", r"\bsquad\b"),
    ("IMDB", r"\bimdb\b"),
    ("MIMIC-III", r"\bmimic-?iii\b"),
    ("MIMIC-IV", r"\bmimic-?iv\b"),
    ("CheXpert", r"\bchexpert\b"),
    ("ChestX-ray14", r"\bchestx-?ray\s*14\b"),
    ("BraTS", r"\bbrats\b"),
    ("LIDC-IDRI", r"\blidc-?idri\b"),
    ("ISIC", r"\bisic\b"),
    ("ADNI", r"\badni\b"),
    ("UCI", r"\buci\b"),
    ("Kaggle", r"\bkaggle\b"),
    ("PubMed", r"\bpubmed\b"),
    ("arXiv", r"\barxiv\b"),
    ("WikiText", r"\bwikitext\b"),
    ("Penn Treebank", r"\bpenn treebank\b"),
    ("AG News", r"\bag\s*news\b"),
    ("Twitter", r"\btwitter\b"),
    ("Reddit", r"\breddit\b"),
    ("Cora", r"\bcora\b"),
    ("CiteSeer", r"\bciteseer\b"),
    ("KITTI", r"\bkitti\b"),
    ("Credit Card Fraud Dataset", r"\bcredit card fraud\b"),
    ("S&P 500", r"\bs&p\s*500\b"),
    ("Yahoo Finance", r"\byahoo finance\b"),
    ("NSL-KDD", r"\bnsl-?kdd\b"),
    ("CICIDS", r"\bcic-?ids\d*\b"),
    ("IEEE-CIS", r"\bieee-?cis\b"),
    ("MedQA", r"\bmedqa\b"),
    ("SciQ", r"\bsciq\b"),
]

DOMAIN_KEYWORDS: Dict[str, List[str]] = {
    "Medical AI & Healthcare": [
        "medical", "clinical", "patient", "diagnosis", "mri", "ct scan", "x-ray", "pathology",
        "healthcare", "disease", "tumor", "cancer", "retinal", "biomedical", "ecg",
    ],
    "Natural Language Processing": [
        "nlp", "language model", "sentiment", "translation", "summarization", "question answering",
        "tokenization", "named entity", "corpus", "bert", "gpt", "llm", "text classification",
    ],
    "Computer Vision": [
        "image classification", "object detection", "segmentation", "pixel", "convolutional",
        "visual", "video", "yolo", "resnet", "imagenet", "opencv", "vision transformer",
    ],
    "Financial AI & Fraud Detection": [
        "stock", "fraud", "financial", "credit card", "portfolio", "trading", "anomaly detection",
        "transaction", "forecasting", "market prediction", "bank", "risk",
    ],
    "Cybersecurity": [
        "intrusion detection", "malware", "phishing", "cybersecurity", "attack", "vulnerability",
        "network traffic", "botnet", "encryption", "adversarial",
    ],
    "Graph ML & Knowledge Graphs": [
        "knowledge graph", "graph neural", "node classification", "link prediction", "ontology",
        "gnn", "gcn", "social network", "citation network",
    ],
    "Information Retrieval & RAG": [
        "retrieval", "semantic search", "bm25", "vector database", "embedding", "reranking",
        "chromadb", "rag", "passage", "query",
    ],
    "Reinforcement Learning & Robotics": [
        "reinforcement learning", "reward", "policy", "robotics", "autonomous", "agent",
        "navigation", "control", "simulation", "mdp",
    ],
    "Machine Learning & Data Science": [
        "classification", "regression", "clustering", "feature extraction", "supervised",
        "unsupervised", "ensemble", "dataset", "training", "validation",
    ],
}

METRIC_REGEX = re.compile(
    r"\b(?:accuracy|f1(?:-score)?|precision|recall|auc(?:-roc)?|roc-auc|rmse|mae|mse|mape|"
    r"bleu(?:-?\d)?|rouge(?:-[12l])?|mAP|IoU|dice(?:\s+score)?|perplexity|r2)\s*"
    r"(?:of|=|:|is|reached|achieved|was)?\s*(\d{1,3}(?:\.\d{1,4})?\s*%?)",
    re.IGNORECASE,
)

_spacy_nlp = None
_spacy_checked = False


def _get_spacy_model():
    """Optionally load spaCy en_core_web_sm without failing if absent."""
    global _spacy_nlp, _spacy_checked
    if _spacy_checked:
        return _spacy_nlp
    _spacy_checked = True
    try:
        import spacy  # type: ignore

        _spacy_nlp = spacy.load("en_core_web_sm")
        logger.info("Loaded spaCy model en_core_web_sm.")
    except Exception:
        _spacy_nlp = None
    return _spacy_nlp


def get_stopwords() -> Set[str]:
    """Return NLTK English stopwords merged with academic stopwords."""
    words = set(BUILTIN_STOPWORDS)
    try:
        from nltk.corpus import stopwords

        words.update(stopwords.words("english"))
    except Exception:
        pass
    return words


def tokenize_for_search(text: str) -> List[str]:
    """Fast, reliable lowercase alphanumeric tokenizer with stopword filtering."""
    if not text:
        return []
    tokens = re.findall(r"[a-zA-Z0-9][a-zA-Z0-9\-\+]*", text.lower())
    stops = BUILTIN_STOPWORDS
    return [t for t in tokens if len(t) > 1 and t not in stops]


def split_sentences(text: str) -> List[str]:
    """Split text into clean academic sentences without requiring punkt download."""
    if not text:
        return []
    compact = re.sub(r"\s+", " ", text).strip()
    raw_sents = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", compact)
    return [s.strip() for s in raw_sents if 25 <= len(s.strip()) <= 650]


def extract_keywords(text: str, top_k: int = 12) -> List[str]:
    """Extract informative unigrams and bigrams using frequency scoring."""
    if not text:
        return []
    stops = get_stopwords()
    words = re.findall(r"\b[a-zA-Z][a-zA-Z\-]{2,}\b", text.lower())
    filtered = [w for w in words if w not in stops]

    uni_counts = Counter(filtered)
    bi_counts: Counter[str] = Counter()
    for i in range(len(filtered) - 1):
        w1, w2 = filtered[i], filtered[i + 1]
        if w1 != w2 and len(w1) > 2 and len(w2) > 2:
            bi_counts[f"{w1} {w2}"] += 1

    candidates: List[Tuple[str, float]] = []
    for phrase, cnt in bi_counts.most_common(40):
        if cnt >= 2:
            candidates.append((phrase.title(), cnt * 1.6))
    for word, cnt in uni_counts.most_common(40):
        if cnt >= 2:
            candidates.append((word.title(), float(cnt)))

    candidates.sort(key=lambda x: x[1], reverse=True)
    result: List[str] = []
    seen: Set[str] = set()
    for term, _ in candidates:
        low = term.lower()
        if low in seen:
            continue
        seen.add(low)
        result.append(term)
        if len(result) >= top_k:
            break
    return result


def extract_algorithms(text: str) -> List[str]:
    """Identify algorithms, models, and architectures mentioned in the paper."""
    if not text:
        return []
    found: List[str] = []
    for label, pattern in KNOWN_ALGORITHMS:
        if re.search(pattern, text, re.IGNORECASE):
            found.append(label)
    return dedupe_preserve_order(found)


def extract_datasets(text: str) -> List[str]:
    """Identify benchmark datasets mentioned in the paper."""
    if not text:
        return []
    found: List[str] = []
    for label, pattern in KNOWN_DATASETS:
        if re.search(pattern, text, re.IGNORECASE):
            found.append(label)

    # Generic pattern for "X dataset"
    for m in re.finditer(r"\b([A-Z][A-Za-z0-9\-]{2,22}(?:\s+[A-Z0-9][A-Za-z0-9\-]{1,18})?)\s+dataset\b", text):
        cand = m.group(1).strip()
        if cand.lower() not in {"the", "this", "our", "proposed", "used", "same", "each", "large", "small", "new"}:
            found.append(cand)

    return dedupe_preserve_order(found)[:15]


def extract_domain(text: str) -> str:
    """Classify the primary research domain using weighted keyword matching."""
    if not text:
        return "General Research"
    low = text.lower()
    best_domain = "General Research"
    best_score = 0
    for domain, kws in DOMAIN_KEYWORDS.items():
        score = sum(low.count(kw) for kw in kws)
        if score > best_score:
            best_score = score
            best_domain = domain
    return best_domain if best_score >= 2 else "General Research"


def extract_named_entities(text: str) -> Dict[str, List[str]]:
    """Extract named entities via spaCy if available, else regex heuristics."""
    sample = (text or "")[:15000]
    entities: Dict[str, List[str]] = {"organizations": [], "people": [], "technologies": []}
    nlp = _get_spacy_model()
    if nlp is not None:
        doc = nlp(sample)
        orgs = [ent.text.strip() for ent in doc.ents if ent.label_ == "ORG" and 2 <= len(ent.text) <= 80]
        people = [ent.text.strip() for ent in doc.ents if ent.label_ == "PERSON" and 3 <= len(ent.text) <= 60]
        entities["organizations"] = dedupe_preserve_order(orgs)[:12]
        entities["people"] = dedupe_preserve_order(people)[:12]
    else:
        orgs = re.findall(
            r"\b((?:University|Institute|Department|Laboratory|College)\s+of\s+[A-Z][A-Za-z\s]{2,35})\b",
            sample,
        )
        entities["organizations"] = dedupe_preserve_order(orgs)[:10]
    entities["technologies"] = extract_algorithms(sample)[:12]
    return entities


def extract_metrics_text(text: str) -> str:
    """Extract reported quantitative performance metrics from text."""
    if not text:
        return NOT_STATED
    matches: List[str] = []
    for m in METRIC_REGEX.finditer(text):
        snippet = m.group(0).strip()
        if any(ch.isdigit() for ch in snippet):
            matches.append(snippet)
    unique = dedupe_preserve_order(matches)[:8]
    if unique:
        return "; ".join(unique)
    return NOT_STATED


def _find_sentences_matching(sentences: List[str], patterns: List[str], limit: int = 3) -> str:
    regexes = [re.compile(p, re.IGNORECASE) for p in patterns]
    hits: List[str] = []
    for s in sentences:
        if any(r.search(s) for r in regexes):
            hits.append(s)
            if len(hits) >= limit:
                break
    return " ".join(hits).strip() if hits else NOT_STATED


def build_extractive_analysis(
    title: str,
    authors: str,
    publication_year: Optional[int],
    text: str,
    abstract: str = "",
) -> Dict[str, Any]:
    """Build a grounded, non-hallucinated structured paper analysis using NLP rules."""
    source_text = text or ""
    sentences = split_sentences(source_text)
    abs_sents = split_sentences(abstract) if abstract else sentences[:6]

    domain = extract_domain(source_text)
    algorithms = extract_algorithms(source_text)
    datasets = extract_datasets(source_text)
    keywords = extract_keywords(source_text, top_k=10)
    metrics = extract_metrics_text(source_text)

    objectives = _find_sentences_matching(
        abs_sents + sentences[:35],
        [r"\b(?:objective|aims? to|goal is|we propose|in this paper,? we|this study investigates|we aim|purpose of)\b"],
        limit=2,
    )
    problem_statement = _find_sentences_matching(
        abs_sents + sentences[:40],
        [r"\b(?:problem|challenge|bottleneck|struggles? to|difficult(?:y|ies)|remains? challenging|existing methods?)\b"],
        limit=2,
    )
    methodology = _find_sentences_matching(
        sentences,
        [r"\b(?:methodology|proposed (?:method|approach|framework|model|architecture)|we employ|we train|we design|pipeline consists|implemented using)\b"],
        limit=3,
    )
    experimental_setup = _find_sentences_matching(
        sentences,
        [r"\b(?:experimental setup|hyperparameter|learning rate|batch size|epochs?|split|cross-validation|trained on|gpu|optimizer|adam)\b"],
        limit=3,
    )
    main_findings = _find_sentences_matching(
        sentences,
        [r"\b(?:results? show|findings? indicate|outperforms?|achieves?|demonstrates? that|we observe|significant(?:ly)? improve)\b"],
        limit=3,
    )
    contributions = _find_sentences_matching(
        sentences,
        [r"\b(?:contribution|novel|we introduce|main contributions?|first to|key advantage)\b"],
        limit=3,
    )
    limitations = _find_sentences_matching(
        sentences,
        [r"\b(?:limitation|drawback|weakness|however,? the|restricted to|fails? to|constraint|trade-off|sensitive to|high computational)\b"],
        limit=3,
    )
    future_directions = _find_sentences_matching(
        sentences,
        [r"\b(?:future work|future research|future direction|plan to|in future|could be extended|further investigation|next step)\b"],
        limit=3,
    )

    # Build grounded summaries
    short_basis = abstract if abstract else (" ".join(sentences[:3]) if sentences else NOT_STATED)
    summary_short = truncate_text(short_basis, max_chars=420)

    detailed_parts = [
        f"**Overview**: {summary_short}",
        f"**Research Domain**: {domain}",
        f"**Problem & Objectives**: {objectives if objectives != NOT_STATED else problem_statement}",
        f"**Methodology**: {methodology}",
        f"**Key Findings & Metrics**: {main_findings if main_findings != NOT_STATED else metrics}",
        f"**Limitations**: {limitations}",
    ]
    summary_detailed = "\n\n".join(detailed_parts)

    tech_parts = [
        f"**Algorithms / Models**: {', '.join(algorithms) if algorithms else NOT_STATED}",
        f"**Datasets**: {', '.join(datasets) if datasets else NOT_STATED}",
        f"**Experimental Setup**: {experimental_setup}",
        f"**Quantitative Metrics**: {metrics}",
        f"**Keywords**: {', '.join(keywords[:8]) if keywords else NOT_STATED}",
    ]
    summary_technical = "\n\n".join(tech_parts)

    summary_methodology = (
        f"**Methodology**: {methodology}\n\n"
        f"**Algorithms Used**: {', '.join(algorithms) if algorithms else NOT_STATED}\n\n"
        f"**Experimental Setup**: {experimental_setup}"
    )
    summary_findings = (
        f"**Main Findings**: {main_findings}\n\n"
        f"**Performance Metrics**: {metrics}\n\n"
        f"**Research Contributions**: {contributions}"
    )
    summary_limitations = (
        f"**Reported Limitations**: {limitations}\n\n"
        f"**Future Research Directions**: {future_directions}"
    )

    return {
        "research_title": title or NOT_STATED,
        "authors": authors or NOT_STATED,
        "publication_year": str(publication_year) if publication_year else NOT_STATED,
        "research_domain": domain,
        "research_objectives": objectives,
        "problem_statement": problem_statement,
        "research_methodology": methodology,
        "algorithms_used": algorithms,
        "datasets_used": datasets,
        "experimental_setup": experimental_setup,
        "main_findings": main_findings,
        "results_and_metrics": metrics,
        "research_contributions": contributions,
        "limitations": limitations,
        "future_directions": future_directions,
        "keywords": keywords,
        "summary_short": summary_short,
        "summary_detailed": summary_detailed,
        "summary_technical": summary_technical,
        "summary_methodology": summary_methodology,
        "summary_findings": summary_findings,
        "summary_limitations": summary_limitations,
        "extraction_method": "nlp_fallback",
    }
