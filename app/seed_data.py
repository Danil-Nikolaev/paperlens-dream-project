from __future__ import annotations

SEED_PAPERS: list[dict[str, object]] = [
    {
        "title": "Attention Is All You Need",
        "authors": "Ashish Vaswani, Noam Shazeer, Niki Parmar, Jakob Uszkoreit, Llion Jones, Aidan N. Gomez, Lukasz Kaiser, Illia Polosukhin",
        "year": 2017,
        "venue": "NeurIPS 2017",
        "url": "https://arxiv.org/abs/1706.03762",
        "source_type": "seed",
        "objective": "Заменить рекуррентные и сверточные слои в задачах sequence-to-sequence на архитектуру целиком на механизме внимания, чтобы ускорить параллельное обучение и лучше моделировать длинные зависимости.",
        "method": "Архитектура Transformer (encoder-decoder) с Multi-Head Scaled Dot-Product Self-Attention, позиционным кодированием, residual-связями и Layer Normalization.",
        "datasets": "WMT 2014 English-to-German, WMT 2014 English-to-French, WSJ Constituency Parsing",
        "metrics": "28.4 BLEU (WMT14 EN-DE), 41.8 BLEU (WMT14 EN-FR), обучение за 3.5 дня на 8 GPU P100",
        "strengths": "Высокий параллелизм обучения по токенам, постоянная длина пути между любыми позициями в последовательности, сильный прирост качества перевода при меньших затратах FLOPs.",
        "limitations": "Квадратичная сложность self-attention O(N^2) по времени и памяти ограничивает длину контекста без дополнительных оптимизаций.",
        "key_quotes": [
            "We propose a new simple network architecture, the Transformer, based solely on attention mechanisms, dispensing with recurrence and convolutions entirely.",
            "On the WMT 2014 English-to-German translation task, the big transformer model achieves 28.4 BLEU, improving over existing best results by over 2 BLEU."
        ],
        "tags": ["transformer", "attention", "nlp", "sequence-to-sequence", "architecture"],
        "notes": "Базовая точка отсчета для всех современных LLM и encoder-decoder систем.",
        "extractor_mode": "offline",
        "raw_text": (
            "The dominant sequence transduction models are based on complex recurrent or convolutional neural networks "
            "that include an encoder and a decoder. We propose a new simple network architecture, the Transformer, "
            "based solely on attention mechanisms, dispensing with recurrence and convolutions entirely. "
            "Experiments on two machine translation tasks show these models to be superior in quality while being "
            "more parallelizable and requiring significantly less time to train. Our model uses Multi-Head Scaled "
            "Dot-Product Self-Attention and positional encoding inside stacked encoder and decoder blocks. "
            "On the WMT 2014 English-to-German translation task, the model achieves 28.4 BLEU. On the WMT 2014 "
            "English-to-French translation task, our model establishes a new single-model state-of-the-art BLEU score "
            "of 41.8 after training for 3.5 days on eight GPUs. However, self-attention incurs quadratic complexity "
            "O(n^2) in sequence length, which creates a memory bottleneck for very long inputs."
        ),
    },
    {
        "title": "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks",
        "authors": "Patrick Lewis, Ethan Perez, Aleksandra Piktus, Fabio Petroni, Vladimir Karpukhin, Naman Goyal, Heinrich Kuttler, Mike Lewis, Wen-tau Yih, Tim Rocktaschel, Sebastian Riedel, Douwe Kiela",
        "year": 2020,
        "venue": "NeurIPS 2020",
        "url": "https://arxiv.org/abs/2005.11401",
        "source_type": "seed",
        "objective": "Снизить фактические галлюцинации и упростить обновление знаний в языковых моделях за счет подключения внешней непараметрической базы документов во время генерации.",
        "method": "Гибридная схема RAG: плотный ретривер DPR на индексе Wikipedia + генератор BART; совместная маргинализация по top-k документам (варианты RAG-Sequence и RAG-Token).",
        "datasets": "Natural Questions, TriviaQA, WebQuestions, CuratedTrec, MS MARCO, FEVER",
        "metrics": "44.5 Exact Match (Natural Questions), 56.8 EM (TriviaQA), 72.5 Label Accuracy (FEVER)",
        "strengths": "Позволяет обновлять базу знаний без переобучения весов генератора, повышает фактическую точность и дает проверяемые источники ответа.",
        "limitations": "Качество генерации напрямую зависит от полноты индекса и точности ретривера; при ошибке поиска модель все равно может выдать неверный факт.",
        "key_quotes": [
            "We explore a general-purpose fine-tuning recipe for retrieval-augmented generation (RAG) models which combine pre-trained parametric and non-parametric memory for language generation.",
            "RAG models generate more specific, diverse and factual language than a state-of-the-art parametric-only seq2seq baseline."
        ],
        "tags": ["rag", "retrieval", "llm", "nlp", "knowledge-intensive"],
        "notes": "Классическая архитектура RAG: связка dense retrieval и sequence-to-sequence генератора.",
        "extractor_mode": "offline",
        "raw_text": (
            "Large pre-trained language models store factual knowledge in their parameters, but their ability to access "
            "and precisely manipulate knowledge is still limited and expensive to update. We explore retrieval-augmented "
            "generation (RAG), combining parametric memory from a pre-trained BART seq2seq transformer with non-parametric "
            "memory in the form of a dense vector index of Wikipedia accessed with a Dense Passage Retriever (DPR). "
            "We evaluate RAG-Sequence and RAG-Token on Natural Questions, TriviaQA, WebQuestions, MS MARCO, and FEVER. "
            "RAG achieves 44.5 Exact Match on Natural Questions and 56.8 Exact Match on TriviaQA, outperforming parametric-only "
            "baselines and producing more factual, verifiable generations. A key limitation is sensitivity to retrieval recall "
            "and index freshness when domain corpora shift."
        ),
    },
    {
        "title": "LoRA: Low-Rank Adaptation of Large Language Models",
        "authors": "Edward J. Hu, Yelong Shen, Phillip Wallis, Zeyuan Allen-Zhu, Yuanzhi Li, Shean Wang, Lu Wang, Weizhu Chen",
        "year": 2021,
        "venue": "ICLR 2022",
        "url": "https://arxiv.org/abs/2106.09685",
        "source_type": "seed",
        "objective": "Сделать дообучение больших языковых моделей под прикладные задачи дешевым по памяти и хранению без потери качества и без задержек на инференсе.",
        "method": "Заморозка исходных весов Transformer и добавление обучаемых низкоранговых матриц A и B (ранг r << d) параллельно проекциям внимания W_q и W_v с последующим слиянием весов.",
        "datasets": "GLUE, WikiSQL, MNLI, SAMSum, E2E NLG, WebNLG, DART",
        "metrics": "Снижение обучаемых параметров в 10000 раз (GPT-3 175B), в 3 раза меньше VRAM, 73.4% Accuracy на WikiSQL",
        "strengths": "Нулевой дополнительный latency на инференсе после слияния адаптера, компактные чекпойнты (десятки мегабайт вместо сотен гигабайт), простое переключение задач.",
        "limitations": "Сложнее объединять в одном батче запросы к разным адаптерам без доработки ядра инференса; ранг r и целевые слои нужно подбирать под задачу.",
        "key_quotes": [
            "LoRA freezes the pre-trained model weights and injects trainable rank decomposition matrices into each layer of the Transformer architecture.",
            "Compared to GPT-3 175B fine-tuned with Adam, LoRA can reduce the number of trainable parameters by 10,000 times and the GPU memory requirement by 3 times."
        ],
        "tags": ["lora", "peft", "fine-tuning", "llm", "efficiency"],
        "notes": "Стандарт де-факто для бюджетного дообучения LLM на одном GPU.",
        "extractor_mode": "offline",
        "raw_text": (
            "Full fine-tuning of large language models becomes prohibitively expensive as parameter counts grow into "
            "tens or hundreds of billions. We propose Low-Rank Adaptation (LoRA), which freezes the pre-trained "
            "Transformer weights and injects trainable low-rank decomposition matrices into self-attention projections "
            "W_q and W_v. On RoBERTa, DeBERTa, GPT-2, and GPT-3 175B across GLUE, WikiSQL, SAMSum, and E2E NLG, "
            "LoRA matches or exceeds full fine-tuning quality while reducing trainable parameters by 10,000x and GPU "
            "memory by 3x. Because the low-rank updates merge linearly into the base weights, LoRA introduces zero "
            "additional inference latency. However, batching inputs that require different task adapters simultaneously "
            "remains less straightforward when weights are merged."
        ),
    },
    {
        "title": "FlashAttention: Fast and Memory-Efficient Exact Attention with IO-Awareness",
        "authors": "Tri Dao, Daniel Y. Fu, Stefano Ermon, Atri Rudra, Christopher Re",
        "year": 2022,
        "venue": "NeurIPS 2022",
        "url": "https://arxiv.org/abs/2205.14135",
        "source_type": "seed",
        "objective": "Устранить квадратичный расход памяти и узкое место по пропускной способности GPU HBM при вычислении точного self-attention в трансформерах.",
        "method": "IO-aware алгоритм блочного внимания (tiling) в быстрой памяти GPU SRAM с онлайн-пересчетом softmax и рекомпутацией матрицы внимания на backward pass без записи N x N матрицы в HBM.",
        "datasets": "Long Range Arena, OpenWebText (GPT-2), Wikipedia (BERT-large), Path-X",
        "metrics": "3x ускорение обучения GPT-2, 15% быстрее MLPerf BERT-large, линейная память O(N) вместо O(N^2)",
        "strengths": "Вычисляет математически точный attention без аппроксимаций, открывает длинные контексты (16K-64K токенов) и заметно ускоряет обучение и инференс.",
        "limitations": "Требует низкоуровневой реализации CUDA-ядер под конкретные поколения GPU; ограниченная переносимость на нестандартные маски внимания в первой версии.",
        "key_quotes": [
            "We propose FlashAttention, an IO-aware exact attention algorithm that uses tiling to reduce the number of memory reads/writes between GPU high bandwidth memory (HBM) and GPU on-chip SRAM.",
            "FlashAttention requires O(N) memory in sequence length and yields up to 3x wall-clock speedup on GPT-2."
        ],
        "tags": ["attention", "transformer", "efficiency", "gpu", "systems"],
        "notes": "Напрямую закрывает главную слабость оригинального Transformer (O(N^2) по памяти).",
        "extractor_mode": "offline",
        "raw_text": (
            "Transformers are slow and memory-hungry on long sequences because standard self-attention materializes "
            "an N by N attention matrix in GPU high bandwidth memory (HBM). We argue that making attention algorithms "
            "IO-aware is critical. FlashAttention uses tiling to keep attention blocks inside fast on-chip SRAM and "
            "applies online softmax rescaling with recomputation in the backward pass. FlashAttention computes exact "
            "attention with linear O(N) memory and reduces HBM accesses dramatically. On GPT-2 over OpenWebText and "
            "BERT-large over Wikipedia, it delivers up to 3x speedup and enables long-context models on Long Range Arena "
            "and Path-X. Its main limitation is reliance on custom GPU kernel implementations tied to hardware SRAM sizes."
        ),
    },
    {
        "title": "ReAct: Synergizing Reasoning and Acting in Language Models",
        "authors": "Shunyu Yao, Jeffrey Zhao, Dian Yu, Nan Du, Izhak Shafran, Karthik Narasimhan, Yuan Cao",
        "year": 2022,
        "venue": "ICLR 2023",
        "url": "https://arxiv.org/abs/2210.03629",
        "source_type": "seed",
        "objective": "Объединить пошаговые рассуждения (Chain-of-Thought) и вызов внешних инструментов в одном цикле языкового агента, чтобы бороться с галлюцинациями и ошибками планирования.",
        "method": "Чередование шагов Thought -> Action -> Observation в промпте LLM: модель формулирует план, обращается к API (поиск, среда), читает наблюдение и корректирует дальнейшие действия.",
        "datasets": "HotpotQA, FEVER, ALFWorld, WebShop",
        "metrics": "+34% абсолютного успеха на ALFWorld и +10% на WebShop против imitation/RL бейзлайнов; снижение галлюцинаций на HotpotQA и FEVER",
        "strengths": "Прозрачный и интерпретируемый трейс рассуждений, возможность опираться на внешние факты и легко отлаживать сбои агента.",
        "limitations": "Склонность к зацикливанию на повторяющихся действиях, рост числа токенов контекста и зависимость от качества системных промптов и инструментов.",
        "key_quotes": [
            "We explore the use of LLMs to generate both reasoning traces and task-specific actions in an interleaved manner.",
            "On two interactive decision making benchmarks (ALFWorld and WebShop), ReAct outperforms imitation and reinforcement learning methods by an absolute success rate of 34% and 10% respectively."
        ],
        "tags": ["agents", "reasoning", "llm", "tool-use", "nlp"],
        "notes": "Прямой фундамент для агентских циклов и курса «Разработка ИИ-агентов».",
        "extractor_mode": "offline",
        "raw_text": (
            "Large language models have demonstrated strong reasoning with chain-of-thought prompting, yet internal "
            "reasoning alone lacks access to external world state and suffers from factual hallucination. We propose "
            "ReAct, a paradigm that interleaves verbal reasoning traces (Thought) with environment actions (Action) "
            "and tool feedback (Observation). Evaluated on knowledge-intensive tasks HotpotQA and FEVER as well as "
            "interactive benchmarks ALFWorld and WebShop, ReAct reduces hallucination compared to chain-of-thought "
            "and improves success rate by 34% on ALFWorld and 10% on WebShop. Limitations include longer context "
            "traces, higher token cost, and occasional repetitive search loops when tool outputs are noisy."
        ),
    },
    {
        "title": "Direct Preference Optimization: Your Language Model is Secretly a Reward Model",
        "authors": "Rafael Rafailov, Archit Sharma, Eric Mitchell, Stefano Ermon, Christopher D. Manning, Chelsea Finn",
        "year": 2023,
        "venue": "NeurIPS 2023",
        "url": "https://arxiv.org/abs/2305.18290",
        "source_type": "seed",
        "objective": "Упростить выравнивание языковых моделей по человеческим предпочтениям (alignment), убрав нестабильный цикл RLHF с отдельной reward-моделью и PPO.",
        "method": "Аналитическая репараметризация оптимальной политики под KL-ограничением: обучение LLM напрямую на парах (chosen, rejected) через бинарную кросс-энтропию относительно референсной модели.",
        "datasets": "IMDb Sentiment, Reddit TL;DR Summarization, Anthropic HH-RLHF",
        "metrics": "61% win rate на TL;DR Summarization (выше PPO при температуре 0.0), сопоставимый или выше win rate на HH-RLHF без обучения reward-модели",
        "strengths": "Стабильное обучение без сэмплирования в цикле RL, меньше гиперпараметров и существенно ниже требования к памяти GPU по сравнению с PPO.",
        "limitations": "Чувствительность к качеству и распределению офлайн-пар предпочтений; при длительном обучении возможен сдвиг вероятностей обоих ответов вниз.",
        "key_quotes": [
            "We introduce Direct Preference Optimization (DPO), an algorithm that solves the standard RLHF objective with a simple classification loss without fitting an explicit reward model.",
            "DPO fine-tunes language models to align with human preferences as well as or better than PPO-based RLHF while being substantially simpler and more stable."
        ],
        "tags": ["alignment", "dpo", "llm", "fine-tuning", "preference-optimization"],
        "notes": "Хорошая пара к LoRA для полного цикла адаптации LLM под домен.",
        "extractor_mode": "offline",
        "raw_text": (
            "Reinforcement learning from human feedback (RLHF) aligns large language models with human preferences, "
            "but training a separate reward model and optimizing with PPO is complex, memory-heavy, and unstable. "
            "We derive Direct Preference Optimization (DPO), showing that the KL-constrained reward maximization "
            "objective has a closed-form mapping between reward functions and optimal policies. DPO optimizes the "
            "policy directly on preference pairs using a simple binary cross-entropy loss relative to a reference model. "
            "Across IMDb sentiment control, Reddit TL;DR summarization, and Anthropic HH-RLHF dialogue, DPO matches "
            "or surpasses PPO win rate (reaching 61% on TL;DR) with much simpler training. Limitations include "
            "sensitivity to offline preference data distribution shift and hyperparameter beta tuning."
        ),
    },
]
