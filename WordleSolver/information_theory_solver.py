import collections
import random
import math
import functools # Import functools for lru_cache
import sys # Explicitly import sys for debugging output
from typing import List, Tuple # Import List and Tuple for type hinting
from wordle_game import WordleGame, _word_to_int_tuple, _int_tuple_to_word
from base_solver import BaseWordleSolver

@functools.lru_cache(maxsize=16384) # Cache results for information gain calculations
def _cached_calculate_information_gain(guess_int_tuple: tuple[int, ...], possible_words_frozenset: frozenset[tuple[int, ...]]) -> float:
    """
    Calculates the information gain for a given guess (as integer tuple) against the current
    set of possible words (as integer tuples).
    """
    # Group possible words by the feedback they would give for the current guess
    feedback_patterns = collections.defaultdict(list)
    for word_int_tuple in possible_words_frozenset: # Corrected: use frozenset
        feedback = WordleGame.evaluate_hypothetical_feedback(word_int_tuple, guess_int_tuple)
        feedback_patterns[feedback].append(word_int_tuple)

    # Calculate entropy
    entropy = 0.0
    total_possible_words = len(possible_words_frozenset) # Corrected: use frozenset
    if total_possible_words == 0:
        return 0.0 # No words to gain information from

    for pattern in feedback_patterns:
        group_size = len(feedback_patterns[pattern])
        probability = group_size / total_possible_words
        if probability > 0: # Avoid log(0)
            entropy -= probability * math.log2(probability)
    return entropy

class InformationTheorySolver(BaseWordleSolver):
    """
    A Wordle solver strategy based on maximizing information gain (entropy).
    """
    def __init__(
        self,
        all_valid_guesses_int: List[Tuple[int, ...]],
        hard_mode: bool = False,
        first_guess: str = "TARSE",
        pre_filter_limit: int = 2000,
        final_selection_limit: int = 222,
        positional_frequency_weight: float = 1.0,
        unique_letter_weight: float = 0.5,
        epsilon_exploration_rate: float = 0.25, # New parameter for epsilon-greedy exploration
        seed: int = None,
    ):
        """
        Initializes the InformationTheorySolver.

        Args:
            all_valid_guesses_int (List[Tuple[int, ...]]): The complete set of valid Wordle guesses,
                                                           already converted to integer tuples and sorted.
            hard_mode (bool): Whether the solver is operating in hard mode.
            first_guess (str): The predetermined first guess.
            pre_filter_limit (int): The maximum number of guesses to pre-filter based on
                                    a quick scoring heuristic before full information gain
                                    calculation.
            final_selection_limit (int): The maximum number of guesses to fully evaluate
                                         for information gain.
            positional_frequency_weight (float): Weight for positional letter frequency in pre-scoring.
            unique_letter_weight (float): Weight for unique letters in pre-scoring.
            seed (int): Seed for the random number generator to ensure deterministic behavior.
        """
        self.first_guess = first_guess
        self.pre_filter_limit = pre_filter_limit
        self.final_selection_limit = final_selection_limit
        self.positional_frequency_weight = positional_frequency_weight
        self.unique_letter_weight = unique_letter_weight
        self.epsilon_exploration_rate = epsilon_exploration_rate
        self.local_random = random.Random(seed) if seed is not None else random.Random()

        # Store the provided valid guesses (already in int tuple form and sorted by evaluator)
        # We will pass the original all_valid_guesses_int directly to the super constructor.
        # The InformationTheorySolver will then use its own 'ordered_valid_guesses' for its logic.
        self.ordered_valid_guesses = list(all_valid_guesses_int) # Store as sorted list for deterministic access

        print(f"DEBUG: In InformationTheorySolver.__init__ - self.ordered_valid_guesses assigned: {hasattr(self, 'ordered_valid_guesses')}", file=sys.stderr)
        print(f"DEBUG: In InformationTheorySolver.__init__ - len(self.ordered_valid_guesses): {len(self.ordered_valid_guesses) if hasattr(self, 'ordered_valid_guesses') else 'N/A'}", file=sys.stderr)

        # The BaseWordleSolver expects all_valid_guesses_int.
        # We pass the deterministically ordered list of valid guesses.
        super().__init__(all_valid_guesses_int) # Pass the original parameter directly

        # Re-assign self.all_valid_guesses_int as a frozenset for internal use, if needed,
        # after the super().__init__ call has completed.
        self.all_valid_guesses_int = frozenset(all_valid_guesses_int)

        # Pre-calculate positional frequencies for all valid guesses once for early game pre-scoring
        self.all_guess_positional_frequencies = self._calculate_positional_frequencies(self.ordered_valid_guesses)

        # The current set of possible answers, initialized from all_valid_guesses_int
        # and updated after each guess.
        self.possible_answers_int = set(self.all_valid_guesses_int)

    def _calculate_positional_frequencies(self, word_list_int: list[tuple[int, ...]]) -> list[list[int]]:
        """
        Calculates the frequency of each letter (as integer index) at each of the 5 positions
        across the provided word list (integer tuples).
        Returns a list of lists, where each inner list is a 26-element array representing
        letter counts for a position (0-4).
        """
        positional_frequencies = [[0] * 26 for _ in range(5)]
        for word_int_tuple in word_list_int:
            for i, char_int in enumerate(word_int_tuple):
                positional_frequencies[i][char_int] += 1
        return positional_frequencies

    def _pre_score_guess(self, guess_int_tuple: tuple[int, ...], current_positional_frequencies: list[list[int]]) -> float:
        """
        Quickly scores a potential guess word based on positional letter frequencies and unique letters.
        This is a fast heuristic to filter candidates before full information gain calculation.
        """
        score = 0.0
        
        # Positional frequency component
        for i, char_int in enumerate(guess_int_tuple):
            score += current_positional_frequencies[i][char_int] * self.positional_frequency_weight
        
        # Unique letter component
        score += len(set(guess_int_tuple)) * self.unique_letter_weight

        return score

    def get_best_guess(self, possible_words_int: set[tuple[int, ...]], guesses_taken: int, used_letters_int: set[int]) -> tuple[int, ...]:
        """
        Selects the best guess word (as integer tuple) by maximizing information gain.
        Implements epsilon-greedy candidate injection for robustness.
        """
        if not possible_words_int:
            return ()

        # Use a hardcoded optimal starting word for the first guess to avoid timeouts
        if guesses_taken == 1:
            return _word_to_int_tuple(self.first_guess)

        # If only one answer remains, that's the guess
        if len(possible_words_int) == 1:
            return list(possible_words_int)[0]

        best_guess_int = None
        max_info_gain = -1.0
        is_best_guess_a_possible_word = False # Flag for tie-breaking

        candidate_guesses_to_evaluate_set = set()

        # Dynamically calculate positional letter frequencies based on current possible words
        current_positional_frequencies = self._calculate_positional_frequencies(list(possible_words_int))

        # Create frozenset once for caching
        possible_words_frozenset = frozenset(possible_words_int)

        # --- Epsilon-Greedy Candidate Injection ---
        num_exploratory_candidates = int(self.final_selection_limit * self.epsilon_exploration_rate)
        num_greedy_candidates = self.final_selection_limit - num_exploratory_candidates

        # 1. Add Exploratory Candidates (random sample from all valid guesses)
        # Ensure we don't sample more than available valid guesses
        exploratory_sample_size = min(num_exploratory_candidates, len(self.ordered_valid_guesses))
        exploratory_candidates = self.local_random.sample(self.ordered_valid_guesses, exploratory_sample_size)
        candidate_guesses_to_evaluate_set.update(exploratory_candidates)

        # 2. Add Greedy Candidates (pre-scored from remaining valid guesses)
        # Filter out words already selected as exploratory candidates to avoid duplicates
        all_potential_greedy_candidates = [
            guess for guess in self.ordered_valid_guesses if guess not in candidate_guesses_to_evaluate_set
        ]

        pre_scored_candidates = []
        for guess_int in all_potential_greedy_candidates:
            pre_scored_candidates.append(
                (self._pre_score_guess(guess_int, current_positional_frequencies), guess_int)
            )
        
        # Sort by pre-score (descending) and then by word (ascending for tie-breaking)
        pre_scored_candidates.sort(key=lambda x: (x[0], _int_tuple_to_word(x[1])), reverse=True)

        # Select the top N greedy candidates
        greedy_candidates = [
            guess_int for _, guess_int in pre_scored_candidates[:num_greedy_candidates]
        ]
        candidate_guesses_to_evaluate_set.update(greedy_candidates)

        # 3. Always include the possible answers in the candidate evaluation set
        # This is crucial for hard mode and for ensuring the solver can always guess the answer
        candidate_guesses_to_evaluate_set.update(possible_words_int)

        # Convert to a sorted list for deterministic iteration and apply final selection limit
        final_candidates_for_evaluation = sorted(list(candidate_guesses_to_evaluate_set))
        final_candidates_for_evaluation = final_candidates_for_evaluation[:self.final_selection_limit]

        # Calculate information gain for the selected candidates
        for guess_int_tuple in final_candidates_for_evaluation:
            info_gain = _cached_calculate_information_gain(guess_int_tuple, possible_words_frozenset)
            
            current_guess_is_possible_word = guess_int_tuple in possible_words_int

            if info_gain > max_info_gain:
                max_info_gain = info_gain
                best_guess_int = guess_int_tuple
                is_best_guess_a_possible_word = current_guess_is_possible_word
            elif info_gain == max_info_gain:
                # Tie-breaking: If info gain is equal, prefer a possible word over an exploratory guess.
                # If both are possible words or both are exploratory, prefer alphabetically smaller (due to sorting).
                if current_guess_is_possible_word and not is_best_guess_a_possible_word:
                    best_guess_int = guess_int_tuple
                    is_best_guess_a_possible_word = True
                # If both are possible words or both are exploratory, the alphabetical sort already handles it.
        
        if best_guess_int is None and possible_words_int:
            # Fallback: if no best guess found (e.g., all words are identical or no info gain can be calculated),
            # just pick the first possible word alphabetically.
            return sorted(list(possible_words_int))[0]
            
        return best_guess_int # Correctly return the computed best guess

