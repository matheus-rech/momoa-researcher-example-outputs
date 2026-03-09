import sys
import os
import random
import traceback
import math # Import math for ceil
from benchmark import run_wordle_simulation, load_words, MAX_GUESSES_ALLOWED, HARD_LOSS_PENALTY, ANSWERS_FILE, GUESSES_FILE
from information_theory_solver import InformationTheorySolver
from wordle_game import _word_to_int_tuple

# --- Configuration Constants for Dataset Splitting ---
TRAIN_TEST_SPLIT_SEED = 42 # Static seed for deterministic splitting
TRAIN_POOL_SIZE_PERCENTAGE = 0.8 # 80% for training, 20% for testing

# --- Global variables for word pools (initialized once) ---
TRAIN_POOL = []
TEST_POOL = []
ALL_ANSWERS_STR = []

def initialize_word_pools():
    """
    Loads all answers and deterministically splits them into train and test pools.
    This function should be called once at the start of the script.
    """
    global TRAIN_POOL, TEST_POOL, ALL_ANSWERS_STR
    if not ALL_ANSWERS_STR: # Only initialize if not already done
        ALL_ANSWERS_STR = sorted(list(load_words(ANSWERS_FILE)))
        
        # Deterministically shuffle and split
        temp_answers = list(ALL_ANSWERS_STR)
        
        # Use a local random instance for splitting to avoid interfering with other random states
        split_rng = random.Random(TRAIN_TEST_SPLIT_SEED)
        split_rng.shuffle(temp_answers)

        train_size = math.ceil(len(temp_answers) * TRAIN_POOL_SIZE_PERCENTAGE)
        TRAIN_POOL = temp_answers[:train_size]
        TEST_POOL = temp_answers[train_size:]
        
        print(f"Initialized word pools: Train={len(TRAIN_POOL)} words, Test={len(TEST_POOL)} words", file=sys.stderr)


def evaluate_single_seed_benchmark(seed: int) -> float:
    """
    Runs a benchmark for the InformationTheorySolver for a single random seed
    and returns the Smart Metric Score. Parameters are read from environment variables.
    """
    try:
        initialize_word_pools() # Ensure pools are initialized

        # --- Parse Parameters from Environment Variables ---
        positional_frequency_weight = float(os.environ.get("POSITIONAL_FREQUENCY_WEIGHT", 1.0))
        unique_letter_weight = float(os.environ.get("UNIQUE_LETTER_WEIGHT", 0.5))
        early_game_final_candidate_selection_limit = int(os.environ.get("EARLY_GAME_FINAL_CANDIDATE_SELECTION_LIMIT", 30))
        mid_game_final_candidate_selection_limit = int(os.environ.get("MID_GAME_FINAL_CANDIDATE_SELECTION_LIMIT", 100))
        late_game_final_candidate_selection_limit = int(os.environ.get("LATE_GAME_FINAL_CANDIDATE_SELECTION_LIMIT", 200))
        early_game_pre_filter_candidate_limit = int(os.environ.get("EARLY_GAME_PRE_FILTER_CANDIDATE_LIMIT", 500))
        mid_game_pre_filter_candidate_limit = int(os.environ.get("MID_GAME_PRE_FILTER_CANDIDATE_LIMIT", 2000))
        late_game_pre_filter_candidate_limit = int(os.environ.get("LATE_GAME_PRE_FILTER_CANDIDATE_LIMIT", 3000))
        final_selection_limit = int(os.environ.get("FINAL_SELECTION_LIMIT", 222)) # Ensure this is parsed
        epsilon_exploration_rate = float(os.environ.get("EPSILON_EXPLORATION_RATE", 0.25)) # New parameter
        
        dataset_mode = os.environ.get("DATASET_MODE", "TRAIN").upper()

        # --- Determine N_WORDS_TO_TEST and secret_words_to_test_str based on DATASET_MODE ---
        if dataset_mode == "TRAIN":
            N_WORDS_TO_TEST = 10
            current_pool = TRAIN_POOL
            # Use the provided seed for sampling from the TRAIN_POOL
            sampling_rng = random.Random(seed) 
        elif dataset_mode == "TEST":
            N_WORDS_TO_TEST = 20
            current_pool = TEST_POOL
            # Use a different seed for sampling from the TEST_POOL to ensure distinct validation sets
            sampling_rng = random.Random(seed + 1000) # Offset seed for test set
        else:
            raise ValueError(f"Invalid DATASET_MODE: {dataset_mode}. Must be 'TRAIN' or 'TEST'.")

        # Ensure N_WORDS_TO_TEST does not exceed the pool size
        if N_WORDS_TO_TEST > len(current_pool):
            N_WORDS_TO_TEST = len(current_pool)
            print(f"WARNING: N_WORDS_TO_TEST adjusted to {N_WORDS_TO_TEST} due to pool size.", file=sys.stderr)

        secret_words_to_test_str = sampling_rng.sample(current_pool, N_WORDS_TO_TEST)
        
        valid_guesses_str = load_words(GUESSES_FILE)
        valid_guesses_int_tuples = sorted([_word_to_int_tuple(word) for word in valid_guesses_str])

        solver = InformationTheorySolver(
            all_valid_guesses_int=valid_guesses_int_tuples,
            positional_frequency_weight=positional_frequency_weight,
            unique_letter_weight=unique_letter_weight,
            final_selection_limit=final_selection_limit, # Ensure this is passed
            epsilon_exploration_rate=epsilon_exploration_rate,
            seed=seed # Pass the seed to the solver for internal determinism
        )

        # Use the provided seed for the solver's internal random operations
        solver.local_random.seed(seed)

        total_guesses = 0
        total_hard_losses = 0
        
        for secret_word_str in secret_words_to_test_str:
            guesses_taken, is_hard_loss = run_wordle_simulation(
                secret_word_str, solver, valid_guesses_int_tuples
            )
            total_guesses += guesses_taken
            if is_hard_loss:
                total_hard_losses += 1

        average_guesses = total_guesses / N_WORDS_TO_TEST
        smart_metric_score = average_guesses + (total_hard_losses * HARD_LOSS_PENALTY)
        print(f"[OPTIMIZER_METRIC]: {smart_metric_score}")
        return smart_metric_score
    except Exception as e:
        print(f"ERROR: Unhandled exception in evaluate_single_seed_benchmark (seed={seed}, DATASET_MODE={os.environ.get('DATASET_MODE', 'N/A')}): {e}", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        sys.stderr.flush()
        sys.exit(1)




if __name__ == "__main__":
    # The Optimizer tool injects RANDOM_SEED as an environment variable when trials > 1
    seed = int(os.environ.get("RANDOM_SEED", 0)) # Default to 0 if not set (e.g., for local testing)
    evaluate_single_seed_benchmark(seed)
