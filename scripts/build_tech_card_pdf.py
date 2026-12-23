from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHROME_BIN = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
HTML_OUT = ROOT / "docs" / "tech_card.html"
PDF_OUT = ROOT / "TECH_CARD.pdf"
BENCH_PATH = ROOT / "docs" / "benchmarks.json"


def build_html(bench: dict) -> str:
    assets = "assets"
    export_kb = bench["export_size_bytes"] / 1024.0
    return f"""<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <title>Tech-карта проекта PaperLens</title>
  <style>
    @page {{
      size: A4;
      margin: 11mm 12mm 11mm 12mm;
    }}

    * {{
      box-sizing: border-box;
    }}

    body {{
      margin: 0;
      color: #16241e;
      font-family: "Helvetica Neue", Helvetica, Arial, sans-serif;
      font-size: 9.2pt;
      font-weight: 400;
      line-height: 1.42;
      background: #ffffff;
    }}

    .hero {{
      background: linear-gradient(135deg, #103b30 0%, #155947 100%);
      color: #ffffff;
      border-radius: 10px;
      padding: 15px 18px;
      margin-bottom: 10px;
    }}

    .hero-eyebrow {{
      font-size: 7.5pt;
      text-transform: uppercase;
      letter-spacing: 0.11em;
      color: #a8e3cb;
      font-weight: 700;
      margin: 0 0 4px;
    }}

    .hero h1 {{
      margin: 0 0 5px;
      font-size: 19pt;
      font-weight: 700;
      line-height: 1.15;
      letter-spacing: -0.02em;
    }}

    .hero-lead {{
      margin: 0 0 10px;
      font-size: 9.5pt;
      color: #e4f4ed;
    }}

    .hero code {{
      background: rgba(255, 255, 255, 0.16);
      color: #ffffff;
    }}

    .hero-meta {{
      display: grid;
      grid-template-columns: 1fr 1fr 1.1fr 1.5fr;
      gap: 8px;
      border-top: 1px solid rgba(255, 255, 255, 0.22);
      padding-top: 8px;
      font-size: 8.2pt;
    }}

    .hero-meta div strong {{
      display: block;
      color: #a8e3cb;
      font-size: 7pt;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      margin-bottom: 1px;
    }}

    .kpi-strip {{
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 7px;
      margin: 0 0 10px;
    }}

    .kpi {{
      border: 1px solid #d7e2dc;
      background: #f6faf8;
      border-radius: 8px;
      padding: 7px 10px;
    }}

    .kpi-val {{
      font-size: 12.8pt;
      font-weight: 700;
      color: #0f6b53;
      line-height: 1.1;
    }}

    .kpi-lbl {{
      font-size: 7.6pt;
      color: #53665d;
      margin-top: 2px;
    }}

    h2 {{
      font-size: 11.8pt;
      font-weight: 700;
      color: #103b30;
      border-bottom: 1.5px solid #d7e2dc;
      padding-bottom: 3px;
      margin: 11px 0 6px;
      break-after: avoid;
      page-break-after: avoid;
    }}

    h3 {{
      font-size: 9.5pt;
      font-weight: 700;
      color: #16241e;
      margin: 7px 0 4px;
      break-after: avoid;
      page-break-after: avoid;
    }}

    p {{
      margin: 0 0 6px;
    }}

    ul, ol {{
      margin: 3px 0 6px;
      padding-left: 16px;
    }}

    li {{
      margin-bottom: 2.5px;
    }}

    code {{
      font-family: Menlo, Monaco, Consolas, monospace;
      font-size: 8pt;
      background: #eff4f1;
      padding: 1px 4px;
      border-radius: 3px;
      color: #103b30;
    }}

    .two-col {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 9px;
      margin: 6px 0;
    }}

    .box {{
      border: 1px solid #d9e3dd;
      background: #fafcfa;
      border-radius: 8px;
      padding: 8px 11px;
      break-inside: avoid;
    }}

    .box h3 {{
      margin-top: 0;
    }}

    .box-accent {{
      border-left: 3px solid #0f6b53;
    }}

    .box-warn {{
      border-left: 3px solid #b85a1c;
      background: #fffaf6;
    }}

    table {{
      width: 100%;
      border-collapse: collapse;
      margin: 5px 0 8px;
      font-size: 8.3pt;
    }}

    th, td {{
      border: 1px solid #d7e2dc;
      padding: 3.6px 6px;
      text-align: left;
      vertical-align: top;
    }}

    th {{
      background: #eef5f1;
      color: #103b30;
      font-weight: 700;
    }}

    tr {{
      break-inside: avoid;
    }}

    .diagram-card {{
      border: 1px solid #d7e2dc;
      border-radius: 9px;
      background: #fbfdfb;
      padding: 8px;
      margin: 6px 0 8px;
      break-inside: avoid;
    }}

    .diagram-card svg {{
      width: auto;
      max-width: 100%;
      height: 41mm;
      display: block;
      margin: 0 auto;
    }}

    .diagram-card.diagram-er svg {{
      height: 32mm;
    }}

    .diagram-cap {{
      font-size: 7.8pt;
      color: #53665d;
      margin-top: 4px;
      text-align: center;
    }}

    .shot-card {{
      border: 1px solid #d7e2dc;
      border-radius: 9px;
      padding: 5px 6px;
      background: #ffffff;
      margin: 5px 0 7px;
      break-inside: avoid;
      text-align: center;
    }}

    .shot-card img {{
      max-width: 100%;
      max-height: 79mm;
      width: auto;
      height: auto;
      border-radius: 5px;
      border: 1px solid #e4ebe7;
      display: block;
      margin: 0 auto;
    }}

    .shot-card.shot-compact img {{
      max-height: 82mm;
    }}

    .shot-cap {{
      font-size: 8pt;
      color: #4d6057;
      margin-top: 4px;
      text-align: left;
    }}

    .page-break {{
      break-before: page;
      page-break-before: always;
    }}

    .page-foot {{
      margin-top: 8px;
      padding-top: 6px;
      border-top: 1px solid #d7e2dc;
      font-size: 7.6pt;
      color: #5c7067;
      display: flex;
      justify-content: space-between;
    }}
  </style>
</head>
<body>

  <!-- ==================== PAGE 1 ==================== -->
  <div class="hero">
    <p class="hero-eyebrow">МНАД ВШЭ · Семинар наставника (2 модуль) · Dream Project</p>
    <h1>PaperLens: Tech-карта проекта</h1>
    <p class="hero-lead">Локальный веб-инструмент для разбора ML/NLP-статей, сравнения подходов в матрице, визуализации связей и выгрузки обзора литературы <code>sources_review.md</code>.</p>
    <div class="hero-meta">
      <div><strong>Автор</strong>Данил Николаев</div>
      <div><strong>Преподаватель</strong>Руслан Каюмов</div>
      <div><strong>Стек MVP</strong>FastAPI · SQLite · TF-IDF</div>
      <div><strong>Репозиторий</strong>github.com/Danil-Nikolaev/paperlens-dream-project</div>
    </div>
  </div>

  <div class="kpi-strip">
    <div class="kpi">
      <div class="kpi-val">{bench["pdf_ingest_ms"]:.1f} мс</div>
      <div class="kpi-lbl">Парсинг PDF + авторазбор</div>
    </div>
    <div class="kpi">
      <div class="kpi-val">{bench["memory_rss_mb"]:.1f} МБ</div>
      <div class="kpi-lbl">Память RSS на Apple M1</div>
    </div>
    <div class="kpi">
      <div class="kpi-val">{bench["graph_avg_ms"]:.1f} мс</div>
      <div class="kpi-lbl">Построение TF-IDF графа</div>
    </div>
    <div class="kpi">
      <div class="kpi-val">14 / 14</div>
      <div class="kpi-lbl">Тестов pytest (0.20 с, CI)</div>
    </div>
  </div>

  <h2>1. Идея, проблема и целевая аудитория</h2>
  <p>При подготовке обзора литературы (например, к Чекпойнту 2 ВКР, где нужно разобрать 8-15 источников с выводами сверху и тезисами по каждой работе) процесс обычно распадается на папку с PDF, разрозненные заметки и ручную таблицу. Через несколько дней уже трудно быстро сопоставить датасеты, метрики и ограничения разных работ.</p>
  <p><strong>PaperLens</strong> собирает этот цикл в одном локальном окне браузера: принимает PDF или текст с arXiv ID, раскладывает статью в единую карточку (цель, метод, датасеты, метрики, плюсы, ограничения, цитаты, теги), показывает связи на графе и в один клик выгружает <code>sources_review.md</code>.</p>
  <div class="two-col">
    <div class="box box-accent">
      <h3>Целевая аудитория</h3>
      <ul>
        <li>Студенты магистратуры: подготовка обзора источников к Чекпойнту 2 ВКР и курсовым по ML/NLP.</li>
        <li>ML-инженеры и исследователи, которым нужен локальный конспект статей без платных подписок.</li>
      </ul>
    </div>
    <div class="box">
      <h3>Почему это «проект мечты»</h3>
      <ul>
        <li>Решает живую учебную задачу прямо сейчас, на стыке 2 и 3 модулей МНАД.</li>
        <li>Работает офлайн на ноутбуке с 8 GB RAM, а при желании подключается к <code>qubs.dev</code> или локальной LLM.</li>
      </ul>
    </div>
  </div>

  <h2>2. Продуктовые сценарии (User Flow) и границы MVP</h2>
  <ol>
    <li><strong>Старт на живой библиотеке:</strong> после запуска уже доступны 6 классических ML/NLP/LLM-статей (Transformer, RAG, LoRA, FlashAttention, ReAct, DPO) с тегами, цитатами и ссылками на arXiv.</li>
    <li><strong>Импорт статьи:</strong> загрузка PDF (до 10 МБ, до 60 страниц) или вставка текста/arXiv ID; офлайн-парсер (или LLM через <code>.env</code>) раскладывает материал по полям карточки.</li>
    <li><strong>Сравнение в матрице:</strong> выбор статей чекбоксами, фильтрация по тегу и сортировка по году, сравнение задачи, архитектуры, датасетов, метрик и ограничений в одной таблице.</li>
    <li><strong>Анализ графа связей:</strong> интерактивный SVG-граф по косинусному сходству TF-IDF и общим тегам с ползунком порога и инспектором ближайших работ.</li>
    <li><strong>Экспорт обзора:</strong> выгрузка <code>sources_review.md</code> (сводные выводы сверху, сводная таблица и карточки со ссылками).</li>
  </ol>

  <table>
    <thead>
      <tr><th style="width:50%;">Реализовано в MVP</th><th style="width:50%;">Вынесено на следующие итерации</th></tr>
    </thead>
    <tbody>
      <tr>
        <td>Одностраничный веб-UI (Библиотека, Матрица, Граф, Загрузка) без npm-бандлера и CDN.</td>
        <td>Многопользовательский доступ, роли и облачная синхронизация.</td>
      </tr>
      <tr>
        <td>Двухрежимный экстрактор: детерминированный офлайн NLP + опциональный OpenAI-compatible LLM.</td>
        <td>OCR для отсканированных PDF без текстового слоя.</td>
      </tr>
      <tr>
        <td>SQLite (WAL), валидация PDF, экспорт <code>sources_review.md</code>, 14 автотестов и GitHub Actions CI.</td>
        <td>Автоскачивание PDF по DOI/arXiv, локальные dense-эмбеддинги, экспорт BibTeX/LaTeX.</td>
      </tr>
    </tbody>
  </table>

  <div class="page-foot">
    <span>PaperLens · Tech-карта проекта</span>
    <span>Страница 1 из 4</span>
  </div>

  <!-- ==================== PAGE 2 ==================== -->
  <div class="page-break"></div>

  <h2>3. Архитектура системы</h2>
  <p>Приложение собрано как компактный монолит на одном процессе Python. FastAPI одновременно обслуживает REST API и раздает статический SPA-интерфейс, а база статей и телеметрия запусков лежат в локальном файле SQLite.</p>

  <div class="diagram-card">
    <svg viewBox="0 0 820 242" xmlns="http://www.w3.org/2000/svg" font-family="Helvetica Neue, Helvetica, Arial, sans-serif">
      <defs>
        <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#4f6c61"/>
        </marker>
      </defs>
      <rect x="14" y="54" width="170" height="128" rx="9" fill="#eef6f2" stroke="#0f6b53" stroke-width="1.5"/>
      <text x="99" y="80" text-anchor="middle" font-size="12" font-weight="700" fill="#103b30">Web UI (SPA)</text>
      <text x="99" y="98" text-anchor="middle" font-size="9.5" fill="#3a5248">HTML / CSS / Vanilla JS</text>
      <text x="99" y="118" text-anchor="middle" font-size="9.2" fill="#4f655c">• Библиотека и карточки</text>
      <text x="99" y="133" text-anchor="middle" font-size="9.2" fill="#4f655c">• Матрица сравнения</text>
      <text x="99" y="148" text-anchor="middle" font-size="9.2" fill="#4f655c">• Интерактивный SVG-граф</text>
      <text x="99" y="163" text-anchor="middle" font-size="9.2" fill="#4f655c">• Экспорт Markdown</text>

      <rect x="236" y="64" width="150" height="108" rx="9" fill="#ffffff" stroke="#16241e" stroke-width="1.5"/>
      <text x="311" y="92" text-anchor="middle" font-size="12" font-weight="700" fill="#16241e">FastAPI Service</text>
      <text x="311" y="109" text-anchor="middle" font-size="9.5" fill="#53665d">app/main.py</text>
      <text x="311" y="129" text-anchor="middle" font-size="9.2" fill="#4f655c">REST JSON API</text>
      <text x="311" y="144" text-anchor="middle" font-size="9.2" fill="#4f655c">Multipart PDF Upload</text>
      <text x="311" y="159" text-anchor="middle" font-size="9.2" fill="#4f655c">/api/health telemetry</text>

      <rect x="442" y="12" width="170" height="68" rx="8" fill="#f7faf8" stroke="#0f6b53" stroke-width="1.4"/>
      <text x="527" y="34" text-anchor="middle" font-size="11" font-weight="700" fill="#103b30">Extractor Engine</text>
      <text x="527" y="50" text-anchor="middle" font-size="9.2" fill="#4f655c">pypdf + Offline NLP (default)</text>
      <text x="527" y="65" text-anchor="middle" font-size="9.2" fill="#4f655c">PDF guards &amp; arXiv parser</text>

      <rect x="648" y="12" width="158" height="68" rx="8" fill="#fffaf5" stroke="#b85a1c" stroke-width="1.4" stroke-dasharray="5,3"/>
      <text x="727" y="34" text-anchor="middle" font-size="10.8" font-weight="700" fill="#8f420e">Optional LLM API</text>
      <text x="727" y="50" text-anchor="middle" font-size="9" fill="#6b4b35">qubs.dev / Ollama (.env)</text>
      <text x="727" y="65" text-anchor="middle" font-size="9" fill="#6b4b35">Safe fallback -> Offline</text>

      <rect x="442" y="94" width="170" height="56" rx="8" fill="#eef3f8" stroke="#1e5c8a" stroke-width="1.4"/>
      <text x="527" y="117" text-anchor="middle" font-size="11" font-weight="700" fill="#174568">SQLite (WAL Mode)</text>
      <text x="527" y="134" text-anchor="middle" font-size="8.7" fill="#375770">papers · paper_tags · analysis_runs</text>

      <rect x="442" y="164" width="170" height="64" rx="8" fill="#f7faf8" stroke="#4f6c61" stroke-width="1.4"/>
      <text x="527" y="186" text-anchor="middle" font-size="10.8" font-weight="700" fill="#16241e">Graph &amp; Exporter</text>
      <text x="527" y="202" text-anchor="middle" font-size="9" fill="#4f655c">TF-IDF + Cosine Similarity</text>
      <text x="527" y="217" text-anchor="middle" font-size="9" fill="#4f655c">sources_review.md builder</text>

      <rect x="648" y="164" width="158" height="64" rx="8" fill="#eef6f2" stroke="#0f6b53" stroke-width="1.4"/>
      <text x="727" y="188" text-anchor="middle" font-size="10.8" font-weight="700" fill="#103b30">sources_review.md</text>
      <text x="727" y="204" text-anchor="middle" font-size="9" fill="#4f655c">Выводы + матрица + карточки</text>
      <text x="727" y="218" text-anchor="middle" font-size="9" fill="#4f655c">Формат Чекпойнта 2 ВКР</text>

      <line x1="184" y1="118" x2="233" y2="118" stroke="#4f6c61" stroke-width="1.5" marker-end="url(#arrow)"/>
      <line x1="386" y1="90" x2="439" y2="48" stroke="#4f6c61" stroke-width="1.4" marker-end="url(#arrow)"/>
      <line x1="612" y1="46" x2="645" y2="46" stroke="#b85a1c" stroke-width="1.4" stroke-dasharray="4,3" marker-end="url(#arrow)"/>
      <line x1="386" y1="122" x2="439" y2="122" stroke="#4f6c61" stroke-width="1.4" marker-end="url(#arrow)"/>
      <line x1="386" y1="150" x2="439" y2="192" stroke="#4f6c61" stroke-width="1.4" marker-end="url(#arrow)"/>
      <line x1="527" y1="150" x2="527" y2="161" stroke="#4f6c61" stroke-width="1.4" marker-end="url(#arrow)"/>
      <line x1="612" y1="196" x2="645" y2="196" stroke="#0f6b53" stroke-width="1.4" marker-end="url(#arrow)"/>
    </svg>
    <div class="diagram-cap">Рис. 1. Компонентная архитектура и потоки данных PaperLens (local-first с опциональным LLM-слоем).</div>
  </div>

  <h2>4. Технический стек и обоснование выбора</h2>
  <table>
    <thead>
      <tr><th style="width:17%;">Слой</th><th style="width:23%;">Инструмент</th><th style="width:60%;">Почему выбран именно он</th></tr>
    </thead>
    <tbody>
      <tr><td>API и сервер</td><td><code>FastAPI</code> + <code>Uvicorn</code></td><td>Строгая валидация Pydantic, автодокументация OpenAPI, старт за ~1 с, минимум кода.</td></tr>
      <tr><td>База данных</td><td><code>SQLite</code> (WAL mode)</td><td>Один локальный файл без отдельного сервера БД; внешние ключи и быстрый поиск по индексам.</td></tr>
      <tr><td>Чтение PDF</td><td><code>pypdf</code></td><td>Чистый Python без нативных бинарных зависимостей; стабильно ставится на Apple M1 и в Linux CI.</td></tr>
      <tr><td>NLP и граф</td><td><code>scikit-learn</code> (TF-IDF)</td><td>Косинусное сходство на CPU за ~3 мс, детерминированный результат без интернета и GPU.</td></tr>
      <tr><td>LLM-слой</td><td><code>httpx</code> + OpenAI API</td><td>Независимость от одного провайдера: через <code>.env</code> подключается <code>qubs.dev</code>, Ollama или vLLM.</td></tr>
      <tr><td>Интерфейс</td><td>HTML / CSS / JS + SVG</td><td>Без <code>node_modules</code> и внешних CDN; работает полностью офлайн и быстро открывается.</td></tr>
    </tbody>
  </table>

  <h2>5. Модель данных, API и алгоритмическая часть</h2>
  <div class="diagram-card diagram-er">
    <svg viewBox="0 0 820 176" xmlns="http://www.w3.org/2000/svg" font-family="Helvetica Neue, Helvetica, Arial, sans-serif">
      <rect x="14" y="10" width="292" height="156" rx="8" fill="#ffffff" stroke="#1e5c8a" stroke-width="1.4"/>
      <rect x="14" y="10" width="292" height="24" rx="8" fill="#1e5c8a"/>
      <text x="26" y="26" font-size="10.5" font-weight="700" fill="#ffffff">papers (основная карточка статьи)</text>
      <text x="26" y="49" font-size="9" fill="#16241e"><tspan font-weight="700">id</tspan> INTEGER PK · title · authors · year · venue · url</text>
      <text x="26" y="65" font-size="9" fill="#16241e">source_type ('seed' | 'pdf' | 'text' | 'arxiv')</text>
      <text x="26" y="81" font-size="9" fill="#16241e">raw_text TEXT · extractor_mode ('offline' | 'llm')</text>
      <text x="26" y="97" font-size="9" fill="#16241e">objective · method · datasets · metrics</text>
      <text x="26" y="113" font-size="9" fill="#16241e">strengths · limitations · key_quotes_json</text>
      <text x="26" y="129" font-size="9" fill="#16241e">notes · created_at · updated_at</text>
      <text x="26" y="151" font-size="8.3" fill="#53665d">Индекс: idx_papers_year (year)</text>

      <rect x="366" y="10" width="208" height="80" rx="8" fill="#ffffff" stroke="#0f6b53" stroke-width="1.4"/>
      <rect x="366" y="10" width="208" height="24" rx="8" fill="#0f6b53"/>
      <text x="378" y="26" font-size="10.5" font-weight="700" fill="#ffffff">paper_tags (M:N теги)</text>
      <text x="378" y="49" font-size="9" fill="#16241e"><tspan font-weight="700">paper_id</tspan> INTEGER FK (CASCADE)</text>
      <text x="378" y="65" font-size="9" fill="#16241e"><tspan font-weight="700">tag</tspan> TEXT · PK (paper_id, tag)</text>
      <text x="378" y="81" font-size="8.3" fill="#53665d">Индекс: idx_paper_tags_tag (tag)</text>

      <rect x="366" y="100" width="208" height="66" rx="8" fill="#ffffff" stroke="#4f6c61" stroke-width="1.4"/>
      <rect x="366" y="100" width="208" height="22" rx="8" fill="#4f6c61"/>
      <text x="378" y="115" font-size="10" font-weight="700" fill="#ffffff">analysis_runs (телеметрия)</text>
      <text x="378" y="137" font-size="8.8" fill="#16241e">id PK · paper_id FK · mode · model_name</text>
      <text x="378" y="153" font-size="8.8" fill="#16241e">duration_ms · char_count · created_at</text>

      <line x1="306" y1="54" x2="366" y2="54" stroke="#0f6b53" stroke-width="1.4"/>
      <text x="336" y="48" text-anchor="middle" font-size="8.8" font-weight="700" fill="#0f6b53">1 : N</text>
      <line x1="306" y1="132" x2="366" y2="132" stroke="#4f6c61" stroke-width="1.4"/>
      <text x="336" y="126" text-anchor="middle" font-size="8.8" font-weight="700" fill="#4f6c61">1 : N</text>

      <rect x="598" y="10" width="208" height="156" rx="8" fill="#f6faf8" stroke="#d7e2dc" stroke-width="1.4"/>
      <text x="610" y="29" font-size="10" font-weight="700" fill="#103b30">Алгоритм разбора и графа</text>
      <text x="610" y="48" font-size="8.6" fill="#16241e">1. Очистка текста и arXiv ID</text>
      <text x="610" y="65" font-size="8.6" fill="#16241e">2. Скоринг предложений по</text>
      <text x="610" y="77" font-size="8.6" fill="#16241e">   маркерам (цель/метод/плюсы)</text>
      <text x="610" y="94" font-size="8.6" fill="#16241e">3. Словарь из 45 датасетов и</text>
      <text x="610" y="106" font-size="8.6" fill="#16241e">   шаблоны числовых метрик</text>
      <text x="610" y="123" font-size="8.6" fill="#16241e">4. TF-IDF (RU+EN стоп-слова)</text>
      <text x="610" y="135" font-size="8.6" fill="#16241e">   и cosine similarity для графа</text>
      <text x="610" y="153" font-size="8.6" fill="#8f420e">5. Опциональный LLM + fallback</text>
    </svg>
    <div class="diagram-cap">Рис. 2. Схема таблиц SQLite и конвейер извлечения данных.</div>
  </div>

  <table>
    <thead>
      <tr><th style="width:31%;">REST API Endpoint</th><th style="width:69%;">Назначение и формат ответа</th></tr>
    </thead>
    <tbody>
      <tr><td><code>GET /api/papers</code> · <code>/api/papers/{{id}}</code></td><td>Поиск/фильтр по тегу и году; карточка статьи + топ-3 похожих работы по TF-IDF.</td></tr>
      <tr><td><code>POST /api/papers/ingest-text</code> · <code>/upload-pdf</code></td><td>Разбор текста/arXiv ID (JSON) или PDF (multipart) с записью телеметрии в <code>analysis_runs</code>.</td></tr>
      <tr><td><code>PATCH /api/papers/{{id}}</code> · <code>POST .../reanalyze</code></td><td>Ручная правка карточки и заметок; повторный разбор текста в офлайн- или LLM-режиме.</td></tr>
      <tr><td><code>GET /api/matrix</code> · <code>/api/graph</code> · <code>/api/export/markdown</code></td><td>Сравнительная матрица, узлы/ребра сходства (<code>threshold</code>) и выгрузка <code>sources_review.md</code>.</td></tr>
    </tbody>
  </table>

  <div class="page-foot">
    <span>PaperLens · Архитектура, стек и модель данных</span>
    <span>Страница 2 из 4</span>
  </div>

  <!-- ==================== PAGE 3 ==================== -->
  <div class="page-break"></div>

  <h2>6. Демонстрация работающего MVP и замеры</h2>
  <p>Скриншоты и замеры сняты с живого локального сервера (<code>uvicorn app.main:app</code>, Apple M1, 8 GB RAM, Python 3.12.8, офлайн-режим).</p>

  <div class="shot-card">
    <img src="{assets}/01_library.png" alt="Библиотека PaperLens">
    <div class="shot-cap"><strong>Экран 1. Библиотека и структурированная карточка:</strong> поиск, фильтр по тегам, выбор статей чекбоксами, карточка FlashAttention, ключевые цитаты и блок «Похожие статьи» (сходство с Attention Is All You Need равно 0.26).</div>
  </div>

  <div class="shot-card">
    <img src="{assets}/02_matrix.png" alt="Сравнительная матрица PaperLens">
    <div class="shot-cap"><strong>Экран 2. Сравнительная матрица источников:</strong> сопоставление статей по году, задаче, архитектуре, датасетам, метрикам и ограничениям с фильтрацией по тегам и сортировкой.</div>
  </div>

  <h3>Реальные замеры производительности (Apple M1, 8 GB RAM, офлайн-режим)</h3>
  <table>
    <thead>
      <tr><th>Сценарий</th><th>Замер</th><th>Комментарий</th></tr>
    </thead>
    <tbody>
      <tr><td>Холодный старт FastAPI + сидинг 6 статей</td><td><strong>{bench["cold_startup_ms"]:.0f} мс</strong></td><td>Время от запуска <code>uvicorn</code> до первого <code>200 OK</code> на <code>/api/health</code></td></tr>
      <tr><td>Память процесса (RSS) / размер SQLite (+WAL)</td><td><strong>{bench["memory_rss_mb"]:.1f} МБ / {bench["db_size_kb"]:.1f} КБ</strong></td><td>1.6% от 8 GB RAM (включая <code>scikit-learn</code> и <code>numpy</code>)</td></tr>
      <tr><td>Разбор текста / загрузка и парсинг PDF</td><td><strong>{bench["text_ingest_ms"]:.2f} / {bench["pdf_ingest_ms"]:.2f} мс</strong></td><td>Полный HTTP-цикл: проверка PDF, парсинг <code>pypdf</code>, запись в БД</td></tr>
      <tr><td>Граф TF-IDF / экспорт <code>sources_review.md</code></td><td><strong>{bench["graph_avg_ms"]:.2f} / {bench["export_avg_ms"]:.2f} мс</strong></td><td>Среднее по 10 запросам; итоговый обзор {export_kb:.1f} КБ (6 статей)</td></tr>
    </tbody>
  </table>

  <div class="page-foot">
    <span>PaperLens · Живой интерфейс и замеры</span>
    <span>Страница 3 из 4</span>
  </div>

  <!-- ==================== PAGE 4 ==================== -->
  <div class="page-break"></div>

  <div class="shot-card shot-compact">
    <img src="{assets}/03_graph.png" alt="Граф связей PaperLens">
    <div class="shot-cap"><strong>Экран 3. Интерактивный граф связей:</strong> ребра по косинусному сходству TF-IDF и общим тегам, настраиваемый порог (0.06), перетаскивание узлов мышкой и инспектор ближайших работ справа.</div>
  </div>

  <h2>7. Как использовался ИИ при разработке и какие баги поймали</h2>
  <p>Человек задавал требования к MVP (local-first, независимость от одного LLM, формат Чекпойнта 2 ВКР), проверял работу в браузере и редактировал тексты. ИИ-агент писал backend, UI, 14 автотестов <code>pytest</code> и скрипты сборки; финальная проверка выполнена в отдельном чистом клоне репозитория.</p>
  <div class="box box-warn">
    <h3>Три реальных бага, пойманных на живом прогоне</h3>
    <ol>
      <li><strong>Заниженный размер БД в <code>/api/health</code> (4 КБ вместо 92 КБ):</strong> в режиме SQLite WAL свежие записи сначала лежат в <code>.db-wal</code>. Исправили метрику, просуммировав <code>.db</code>, <code>.db-wal</code> и <code>.db-shm</code>.</li>
      <li><strong>Размытый TF-IDF (сходство 0.03-0.06):</strong> биграммы и неотфильтрованные русские стоп-слова раздували словарь на 6 статьях. Переход на униграммы и двуязычный стоп-лист поднял сходство родственной пары Attention и FlashAttention до <code>0.26</code>.</li>
      <li><strong>Наложение подписей и ребер в SVG-графе:</strong> на первом скриншоте заголовок RAG вышел за рамку, а бейджи сходства перекрылись в центре. Добавили динамическую ширину плашек, сортировку узлов по теме и сдвиг сталкивающихся меток.</li>
    </ol>
  </div>

  <h2>8. Риски, безопасность и план развития (3 модуль и питч)</h2>
  <div class="two-col">
    <div class="box">
      <h3>Безопасность и ограничения</h3>
      <ul>
        <li><strong>Защита загрузки PDF:</strong> проверка расширения, сигнатуры <code>%PDF-</code>, лимит 10 МБ (HTTP 413), до 60 страниц, отклонение зашифрованных файлов и ограничение текста до 120 000 символов.</li>
        <li><strong>Санитизация и XSS:</strong> очистка имен файлов от <code>../</code>, проверка схем URL (<code>http/https</code>) и рендер пользовательских полей в браузере строго через <code>textContent</code>.</li>
        <li><strong>Секреты:</strong> <code>.env</code> в <code>.gitignore</code>; автотесты проверяют, что API-ключ не утекает в <code>/api/health</code> и в ошибки отката LLM.</li>
        <li><strong>Ограничения:</strong> сканы без текстового слоя требуют OCR; редкие формулировки в офлайн-режиме можно поправить в модальном окне.</li>
      </ul>
    </div>
    <div class="box box-accent">
      <h3>Roadmap на 3 модуль и питч</h3>
      <ul>
        <li><strong>Импорт по arXiv ID / DOI:</strong> опциональная подгрузка метаданных и PDF в один клик с сохранением локальной копии.</li>
        <li><strong>Локальный семантический поиск:</strong> легкие CPU-эмбеддинги (<code>bge-small</code>) по абзацам для точного поиска цитат по запросу.</li>
        <li><strong>Экспорт в BibTeX и LaTeX:</strong> готовый список литературы и сводная таблица для текста ВКР.</li>
        <li><strong>Агент проверки цитат (<code>qubs.dev</code>):</strong> сверка каждого утверждения из сводных выводов с исходным фрагментом статьи.</li>
      </ul>
    </div>
  </div>

  <div class="page-foot">
    <span>PaperLens · Dream Project · МНАД ВШЭ (декабрь 2026) · github.com/Danil-Nikolaev/paperlens-dream-project</span>
    <span>Страница 4 из 4</span>
  </div>
</body>
</html>
"""


def main() -> None:
    bench = json.loads(BENCH_PATH.read_text(encoding="utf-8"))
    html = build_html(bench)
    assert "\u2014" not in html, "Em-dash found in tech_card.html!"
    HTML_OUT.write_text(html, encoding="utf-8")

    cmd = [
        CHROME_BIN,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF_OUT}",
        HTML_OUT.resolve().as_uri(),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not PDF_OUT.exists():
        raise RuntimeError(f"Chrome PDF build failed: {proc.stderr}")

    print(f"Built {PDF_OUT} ({PDF_OUT.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
