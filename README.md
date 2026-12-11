# Palmer Penguins ETL pipeline (Data Project 1)

The ETL pipeline describes the process of extracting, transforming, and loading data. In this case, the ETL piplline is reading the Palmer Penguins CSV, removing rows of missing data or insufficient data, and saving the average body mass, penguin count by species and island, along with cleaned data and rejected data. 
 
Run the command ```bash docker build -t etl-pipeline:0.1.0 .``` in the top level of the data-project-1-etl repository to build the Docker image under the tage 0.1.0. Run the pipleine on the sample data using ```docker run --rm -v "$PWD/data:/app/data:ro" -v "$PWD/output:/app/output" etl-pipeline:0.1.0``` to start a container from the image, move data in the repo to /app/data in the container, make ouput folder /app/output. The contianer will be deleted when the image stops. Run the test using ```bash docker run --rm --entrypoint pytest etl-pipeline:0.1.0```. This command prints passed or failed for each test and exits if any tests fials.

Docker or Rancher are the only platforms required, as the pipeline does not need an environmental variables, passwords, or API keys. This is why there is no .env.

## Architecture

![Architecture: host data/penguins.csv is mounted into the container, flows through Extract, Transform and Load, and is written to the host output/ folder](assets/architecture.svg)

| Stage | Module | What it does |
|---|---|---|
| Extract | `src/etl_pipeline/extract.py` | Reads the CSV with every column as text; fails with a clear error if the file or any of the 8 expected columns is missing. |
| Transform | `src/etl_pipeline/transform.py` | 1. trims whitespace and `NA` / blank cells as missing; missing `sex` becomes `unknown`. 2. removes exact duplicate rows. 3. converts the measurements to floats and `year` to an integer. 4. **rejects** rows with a missing species, island, or body mass, not a number or not positive. 5. adds `body_mass_kg` = `body_mass_g` / 1000. 6. summarizes count and mean `body_mass_kg` by species and island. |
| Load | `src/etl_pipeline/load.py` | Writes the summary, clean and rejected CSV files and `run_metrics.json` to the output folder. |
| Orchestration | `src/etl_pipeline/pipeline.py` | Runs the three stages in order, counts records read, removed, rejected and written, times the run, and provides the command line (`--input`, `--output`). |


## Repository layout

```text
.
├── Dockerfile, .dockerignore
├── pyproject.toml, uv.lock       # dependencies (pandas; pytest in the dev group)
├── src/etl_pipeline/             # extract.py, transform.py, load.py, pipeline.py
├── data/penguins.csv             # sample input (344 rows)
├── expected_output/              # expected results for the sample input
├── output/                       # created by a run (git-ignored except .gitkeep)
├── tests/                        # test_pipeline.py and tests/data/penguins_small.csv
├── assets/architecture.svg       # architecture diagram
└── LICENSE
```

## Credits

- **Data:** Palmer Penguins, collected by Dr. Kristen Gorman and the Palmer
  Station Long Term Ecological Research (LTER) Program, distributed in the
  `palmerpenguins` R package by Allison Horst, Alison Hill and Kristen Gorman
  (2020), <https://allisonhorst.github.io/palmerpenguins/>. Licensed CC0.
  Gorman KB, Williams TD, Fraser WR (2014). *Ecological sexual dimorphism and
  environmental variability within a community of Antarctic penguins (genus
  Pygoscelis).* PLoS ONE 9(3): e90081. <https://doi.org/10.1371/journal.pone.0090081>
- **Code:** written for DS 2022 (University of Virginia), Data Project 1, with
  help from Claude (Anthropic). Uses [pandas](https://pandas.pydata.org/),
  [pytest](https://pytest.org/) and [uv](https://docs.astral.sh/uv/); the
  Dockerfile follows the pattern of DS 2022 Lab 09.

## License

Code: [MIT](LICENSE). Data: CC0 (see Credits).
