# Adam Glapiński - text mining (2016.07-)


- [<span class="toc-section-number">1</span> Data Ingestion &
  Preprocessing Functions](#data-ingestion--preprocessing-functions)
- [<span class="toc-section-number">2</span> Text Corpus
  Loading](#text-corpus-loading)
- [<span class="toc-section-number">3</span> 2.
  Lemmatisation](#2-lemmatisation)
- [<span class="toc-section-number">4</span> Corpus
  Cleaning](#corpus-cleaning)
- [<span class="toc-section-number">5</span> 3. Exploratory Data
  Analysis: Wordcloud](#3-exploratory-data-analysis-wordcloud)
- [<span class="toc-section-number">6</span> 4. Central Bank Narrative
  Shifts vs. Inflation
  (CPI)](#4-central-bank-narrative-shifts-vs-inflation-cpi)

# Data Ingestion & Preprocessing Functions

The python transcription pipeline outputs full conference transcripts to
preserve context for future research. For this report, we isolate
statements delivered exclusively by NBP President Adam Glapiński.

The filtering heuristic assumes that the central bank president accounts
for the majority of spoken tokens.

``` r
process_transcript <- function(file_path) {
  text_data <- readLines(file_path, encoding = "UTF-8")
    
  # Extract the conference date identifier from the file name
  conference_date <- str_remove(basename(file_path), fixed(".txt"))
  
  text_tibble <- tibble(
    doc_id = conference_date,
    text = text_data  
  )

  # Step 1: Identify the primary speaker's token identifier based on frequency
  speaker_frequency <- str_extract(text_data, "^\\[SPEAKER_\\d{2}\\]") |> 
    na.omit() |>
    table() |>
    sort(decreasing = TRUE)
  
  primary_speaker <- names(speaker_frequency)[1]

  # Step 2: Remove other speakers and clean prefix
  result <- text_tibble |> 
    filter(str_starts(text, fixed(primary_speaker))) |>
    mutate(
      text = str_replace(text, fixed(primary_speaker), ""),
      text = str_trim(text)
    )

  return(result)
}
```

# Text Corpus Loading

``` r
directory_path <- "data/transcripts"

# Read and catalog all transcript records
files <- list.files(directory_path, full.names = TRUE, pattern = "*.txt")
text_df <- map(files, process_transcript) |> list_rbind()

# Aggregate text data grouped by specific conference dates
corpus_vector <- text_df |>
  group_by(doc_id) |>
  summarise(text = paste(text, collapse = " ")) |>
  ungroup()
```

# 2. Lemmatisation

Lemmatisation is performed using the udpipe framework utilising the
multi-tag ‘polish-pdb’ language model developed by Charles University.
To ensure repeatability across lower-spec consumer hardware, the output
is cached locally into a serialized RDS archive.

``` r
lemmatised_df_path <- "data/rds/df_lemmatised.rds"

if(!dir.exists(dirname(lemmatised_df_path))) {
  dir.create("data/rds", recursive = TRUE)
}

if(file.exists(lemmatised_df_path)) {
  df_annotated <- readRDS(lemmatised_df_path)
} else {
  # Download and initialize the text parsing model
  model_pl <- udpipe_download_model(language = "polish-pdb")
  model <- udpipe_load_model(model_pl$file_model)
  
  # Multi-threaded worker function for token tagging
  lemmatise <- function(w_data) {
    annotated <- udpipe_annotate(model, x = w_data$text, doc_id = w_data$doc_id)
    return(as.data.frame(annotated))
  }

  # Allocate maximum available CPU cores for parallelized mapping
  max_workers <- parallel::detectCores()
  plan(multisession, workers = max_workers)
  
  df_annotated <- future_map_dfr(
    .x = 1:nrow(corpus_vector), 
    .f = ~lemmatise(corpus_vector[.x, ]),
    .options = furrr_options(seed = TRUE)
  )

  plan(sequential)
  saveRDS(df_annotated, lemmatised_df_path)
}
```

# Corpus Cleaning

We clean the annotated dataset by filtering tokens based on UPOS
(Universal Part-of-Speech) tags and merging specific economic phrases to
keep them together in the term-document matrix.

``` r
# 1. Czyszczenie danych
corpus_vector_lemmatised <- df_annotated |>
# The udpipe model uses UPOS (Universal Part-of-Speech tags) to classify words.
  # Some words might be misclassified, so standard stopwords removal will be applied later.
  # Remove punctuation (PUNCT), numbers (NUM), particles (PART), determiners (DET), and interjections (INTJ)
  filter(!upos %in% c("PUNCT", "NUM", "PART", "DET", "INTJ")) |>

    mutate(lemma = ifelse(is.na(lemma), token, lemma)) |>
    mutate(lemma = tolower(lemma)) |>
    
    # Group data back by conference date
    group_by(doc_id) |>
    summarise(text = paste(lemma, collapse = " ")) |>
    ungroup()

# 2. Merge common phrases so they do not split in the term-document matrix 
corpus_vector_lemmatised <- corpus_vector_lemmatised |>
  mutate(
    # 2.1 Institutions
    text = str_replace_all(text, "rada polityka pieniężny", "RPP"),
    text = str_replace_all(text, "narodowy bank polski", "NBP"),
    text = str_replace_all(text, "narodowy bank polska", "NBP"),
    text = str_replace_all(text, "stopa", "stopa_procentowa"),
    text = str_replace_all(text, "stopa procentowy", "stopa_procentowa"),
    text = str_replace_all(text, "polityka pieniężny", "polityka_pieniężna"),
    text = str_replace_all(text, "złotówka", "złoty"),

    # Other central banks (including typos)
    text = str_replace_all(text, "ebez", "EBC"),
    text = str_replace_all(text, "europejski bank centralny", "EBC"),
    text = str_replace_all(text, "fedz", "FED"),
    text = str_replace_all(text, "bank centralny", "bank_centralny"),

    # 2.2. Macroeconomic vocabulary
    text = str_replace_all(text, "cel inflacyjny", "cel_inflacyjny"),
    text = str_replace_all(text, "wzrost gospodarczy", "wzrost_gospodarczy"),
    text = str_replace_all(text, "rynek praca", "rynek_pracy"),
    text = str_replace_all(text, "presja inflacyjny", "presja_inflacyjna"),
    text = str_replace_all(text, "szok podażowy", "szok_podażowy"),
    text = str_replace_all(text, "podaż pieniądz", "podaż_pieniądza"),
    text = str_replace_all(text, "tarcza antyinflacyjny", "tarcza_antyinflacyjna"),
    text = str_replace_all(text, "wzrost cena", "wzrost_cen"),
    text = str_replace_all(text, "wzrost płaca", "wzrost_płac"),
    text = str_replace_all(text, "projekcja inflacja", "projekcja_inflacji"),
    text = str_replace_all(text, "punkt procentowy", "punkt_procentowy"),
    text = str_replace_all(text, "punkt bazowy", "punkt_bazowy"),
    
    # 2.3. Specific phrases and typos
    text = str_replace_all(text, "płaskowyżyć", "płaskowyż")
  )

# 3. Remove standard conversational fillers and courtesy terms
corpus_vector_lemmatised <- corpus_vector_lemmatised |>
  mutate(
    text = str_remove(text, "dziękować"),
    text = str_remove(text, "państwo"),
    text = str_remove(text, "dzień dobry"),
    text = str_remove(text, "witać"),
    text = str_remove(text, "prosić"),
    text = str_remove(text, "serdecznie"))

# 4. Create text corpus and remove standard Polish stopwords
corpus <- VCorpus(VectorSource(corpus_vector_lemmatised))

stopwords_url <- "https://raw.githubusercontent.com/bieli/stopwords/master/polish.stopwords.txt"
stopwords_path <- "stopwords.txt"
if (!file.exists(stopwords_path)) {
  download.file(url = stopwords_url, destfile = stopwords_path, method = "auto")
}

stopwords_pl <- readLines(stopwords_path, encoding = "UTF-8")
corpus <- tm_map(corpus, removeWords, stopwords_pl)
corpus <- tm_map(corpus, stripWhitespace)
```

# 3. Exploratory Data Analysis: Wordcloud

``` r
tdm <- TermDocumentMatrix(corpus)

m <- as.matrix(tdm)
word_freqs <- sort(rowSums(m), decreasing = TRUE)
df_words <- data.frame(word = names(word_freqs), freq = word_freqs)

set.seed(21)
wordcloud(
  words = df_words$word, 
  freq = df_words$freq, 
  min.freq = 5,
  max.words = 100,
  rot.per = 0.15,
  colors = brewer.pal(8, "Dark2")
)
```

![](report_files/figure-commonmark/unnamed-chunk-6-1.png)

# 4. Central Bank Narrative Shifts vs. Inflation (CPI)

We plot the frequency of specific narrative indicators against the
historical Consumer Price Index (CPI) year-over-year rate in Poland.

``` r
# Data parsing and frequency extraction across time layers
dane_w_czasie <- corpus_vector_lemmatised |>
  mutate(
    data_konf = ym(doc_id), 

    Plaskowyz = str_count(text, "płaskowyż"),
    Zloto = str_count(text, "złoto"),
    Szok = str_count(text, "szok")
  ) |>
  select(data_konf, Plaskowyz, Zloto, Szok) |>
  # "Roztapiamy" tabelę dla ggplot
  pivot_longer(
    cols = c(Plaskowyz, Zloto, Szok), 
    names_to = "Keyword", 
    values_to = "Occurrences"
  )
# ----------------------------------------------------------------

# Load external historical CPI macroeconomic records
inflacja_raw <- read_csv2(
  "data/csv_data/inflacja.csv", 
  locale = locale(encoding = "windows-1250")
)
dane_inflacja <- inflacja_raw |>
  # Wybieramy tylko wskaźnik rok do roku
  filter(`Sposób prezentacji` == "Analogiczny miesiąc poprzedniego roku = 100") |>
  mutate(
    # Tworzymy datę w formacie R
    data_konf = ym(paste(Rok, Miesiąc, sep = "-")),
    # Obliczamy faktyczny procent
    inflacja_proc = Wartość - 100
  ) |>
  select(data_konf, inflacja_proc) |>
  drop_na(inflacja_proc) |>
  filter(data_konf >= as.Date("2016-01-01"))

# Structural patch for the pandemic reporting gap
pusta_konferencja <- expand_grid(
  data_konf = as.Date("2020-10-01"),
  Keyword = c("Plaskowyz", "Zloto", "Szok"),
  Occurrences = NA_real_
)

dane_w_czasie_z_luka <- bind_rows(dane_w_czasie, pusta_konferencja) |>
  arrange(data_konf)

# Plotting
ggplot() +
  
  # COVID-19 Period Annotation
  ggplot2::annotate("rect", xmin = as.Date("2020-03-01"), xmax = as.Date("2021-02-01"), 
           ymin = -Inf, ymax = Inf, alpha = 0.08, fill = "black", color = NA) +
  ggplot2::annotate("text", x = as.Date("2020-06-01"), y = Inf, vjust = 1.5, hjust = -0.15, 
           label = "COVID-19: Press conferences paused", color = "black", 
           fontface = "bold", size = 3.5) +

  # 2023 Parliamentary Election
  geom_vline(xintercept = as.Date("2023-10-15"), linetype = "dashed", 
             color = "darkred", linewidth = 1, alpha = 0.7) +
  ggplot2::annotate("text", x = as.Date("2023-10-15"), y = Inf, vjust = 1.5, hjust = -0.15, 
           label = "Elections\n(15.10.2023)", color = "darkred", 
           fontface = "bold", size = 3.5) +

  geom_line(data = dane_w_czasie, aes(x = data_konf, y = Occurrences, color = Keyword), 
            linetype = "dotted", linewidth = 1, alpha = 0.4) +
  
  geom_line(data = dane_w_czasie_z_luka, aes(x = data_konf, y = Occurrences, color = Keyword), 
            linewidth = 1, alpha = 0.75) +
  
  geom_point(data = dane_w_czasie, aes(x = data_konf, y = Occurrences, color = Keyword), 
             size = 2, alpha = 0.75) +

  geom_line(data = dane_inflacja, aes(x = data_konf, y = inflacja_proc, color = "Inflacja"), 
            linewidth = 0.8, alpha=0.3) +

  theme_minimal() +
  scale_color_manual(values = c(
    "Plaskowyz" = "#d32f2f", 
    "Zloto" = "#fbc02d",     
    "Szok" = "#1976d2",
    "Inflacja" = "black"
  )) +
  scale_x_date(date_breaks = "1 year", date_labels = "%Y", limits = c(as.Date("2016-01-01"), max(dane_w_czasie$data_konf))) +
  
  scale_y_continuous(
    name = "Keyword Token Frequency per Conference",
    sec.axis = sec_axis(~ ., name = "Inflation Rate (%)")
  ) +
  
  labs(
    title = "Central Bank Semantic Patterns vs. Real Inflation Dynamics",
    subtitle = "Tracking anegdotes relative to CPI changes",
    x = "Timeline",
    color = "Legend"
  ) +
  theme(
    plot.title = element_text(face = "bold", size = 15),
    axis.title.y.right = element_text(color = "black", face = "bold"),
    legend.position = "bottom"
  )
```

![](report_files/figure-commonmark/unnamed-chunk-7-1.png)
