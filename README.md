# Hyperparameter Tuning with Cross-Validation

A Python machine-learning exercise that demonstrates honest hyperparameter tuning using cross-validation while keeping the test set untouched until the final evaluation.

The project trains and tunes a `RandomForestRegressor` to predict employee salaries using:

- Years of experience
- Department
- City

## How It Works

1. Loads employee data from PostgreSQL.
2. Cleans missing and invalid values.
3. Splits the data into training and test sets.
4. Evaluates a default model with 5-fold cross-validation.
5. Tunes hyperparameters using `RandomizedSearchCV`.
6. Evaluates the best model once on the held-out test set.

## Setup

Create and activate a virtual environment:

```bash
python -m venv tuning_drill_env
```

On Windows:

```bash
tuning_drill_env\Scripts\activate
```

Install the dependencies:

```bash
pip install -r requirements.txt
```

## Configuration

Create a `.env` file in the project root:

```env
DB_URL=postgresql://user:password@host:5432/database
```

Then update `INDUSTRY` and `LEARNER_SCHEMA` in `config.py` if necessary.

You can verify the database connection with:

```bash
python config.py
```

## Run the Project

```bash
python drill_01_tuning_cv.py
```

The script prints:

- Default model cross-validation MAE
- Best hyperparameters
- Best cross-validation MAE
- Final test-set MAE

## Project Structure

```text
.
├── darko_data/
│   ├── __init__.py
│   └── data.py
├── config.py
├── drill_01_tuning_cv.py
├── requirements.txt
└── README.md
```

## Key Principle

Hyperparameters are selected using only the training data. The test set remains locked away until the final evaluation, providing a more honest estimate of how the model performs on unseen data.
