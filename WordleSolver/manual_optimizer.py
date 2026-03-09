import json
import os

# Define the search space for the InformationTheorySolver's heuristic weights and pre-filtering limits
# This will be passed directly to the @OPTIMIZE tool.
SEARCH_SPACE = {
    "POSITIONAL_FREQUENCY_WEIGHT": [1.9074],
    "UNIQUE_LETTER_WEIGHT": [2.6507],
    "EARLY_GAME_FINAL_CANDIDATE_SELECTION_LIMIT": [47],
    "MID_GAME_FINAL_CANDIDATE_SELECTION_LIMIT": [152],
    "LATE_GAME_FINAL_CANDIDATE_SELECTION_LIMIT": [372],
    "EARLY_GAME_PRE_FILTER_CANDIDATE_LIMIT": [222],
    "MID_GAME_PRE_FILTER_CANDIDATE_LIMIT": [519],
    "LATE_GAME_PRE_FILTER_CANDIDATE_LIMIT": [1652],
}

# Configuration for the Optimizer Tool
OPTIMIZATION_BUDGET = 1 # Budget for Grid Search (fixed parameters)
NUM_TRIALS_PER_CONFIG = 20 # For robustness and statistical significance (Mean/StdDev)
OPTIMIZATION_GOAL = "min" # We want to minimize the Smart Metric Score

# Dependencies for the optimizer_evaluator.py script
OPTIMIZER_EVALUATOR_DEPENDENCIES = [
    "benchmark.py",
    "information_theory_solver.py",
    "wordle_game.py",
    "answers.txt",
    "valid_guesses.txt",
    "base_solver.py",
    "greedy_solver.py",
    "diversity_solver.py"
]

# The DATASET_MODE for this run is "TEST"
os.environ["DATASET_MODE"] = "TEST"


if __name__ == "__main__":
    print(f"Starting Phase C Robust Evaluation (DATASET_MODE={os.environ['DATASET_MODE']})...", file=sys.stderr)
    @OPTIMIZE{optimizer_evaluator.py, OPTIMIZER_EVALUATOR_DEPENDENCIES, json.dumps(SEARCH_SPACE), OPTIMIZATION_GOAL, OPTIMIZATION_BUDGET, NUM_TRIALS_PER_CONFIG}OPTIMIZE
