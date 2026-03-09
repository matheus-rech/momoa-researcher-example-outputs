# Wordle Solver Performance Analysis Report

## Introduction
This report presents a comparative analysis of various Wordle solver strategies, evaluating their effectiveness based on key performance metrics derived from benchmark simulations. The objective is to identify superior algorithms and provide theoretical insights into their performance characteristics, thereby contributing to the understanding of optimal strategies within the Wordle game space.

## Methodology
The performance of four distinct Wordle solver strategies was evaluated: Information Theory Solver, Positional Frequency Solver, Greedy Solver, and Diversity Solver. Each solver was benchmarked using the `benchmark.py` script, simulating 50 Wordle games against a random sample of secret words from `answers.txt`. A fixed random seed (42) was used to ensure reproducibility of results.

The primary metrics for evaluation were:
*   **Average Guesses:** The mean number of guesses required to solve the Wordle.
*   **Hard Losses:** The count of games where the solver failed to guess the secret word within the allowed 6 attempts.
*   **Smart Metric Score:** A composite score calculated as `Average Guesses + (Hard Losses * 10)`, where a lower score indicates better performance.

## Consolidated Performance Data
The following table summarizes the performance metrics for each solver strategy:

| Solver Strategy            | Average Guesses | Hard Losses | Smart Metric Score |
|---|---|---|---|
| Information Theory Solver  | 4.32            | 3           | 34.32              |
| Positional Frequency Solver| 4.62            | 6           | 64.62              |
| Greedy Solver              | 4.84            | 7           | 74.84              |
| Diversity Solver           | 4.96            | 7           | 74.96              |

## Analysis of Solver Performance

### 1. Information Theory Solver
*   **Performance:** This solver achieved the best performance across all metrics: the lowest average guesses (4.32), the fewest hard losses (3), and consequently, the lowest (best) Smart Metric Score (34.32).
*   **Theoretical Insight:** The superior performance of the Information Theory Solver is directly attributable to its foundational principle: maximizing information gain (entropy reduction) with each guess. In Wordle, information gain quantifies how effectively a guess partitions the set of `possible_words` into smaller, more manageable subsets based on the feedback received. By systematically choosing the guess that, on average, yields the most information, this solver efficiently narrows down the search space. This rigorous, mathematically optimal approach ensures that each turn is utilized to its fullest potential in reducing uncertainty, leading to a faster convergence to the secret word and a lower incidence of hard losses. Its strength lies in its adaptive nature, where each guess is chosen not just for its own letter content, but for its ability to differentiate between the remaining possibilities.

### 2. Positional Frequency Solver
*   **Performance:** This solver demonstrated moderate performance, with an average of 4.62 guesses, 6 hard losses, and a Smart Metric Score of 64.62. It outperformed the Greedy and Diversity solvers but was significantly less effective than the Information Theory Solver.
*   **Theoretical Insight:** The Positional Frequency Solver's strategy is based on prioritizing letters that are most common in specific positions within the `possible_words` set. This heuristic is effective in the early stages of the game, as it quickly identifies and confirms the placement of high-frequency letters, thereby reducing the search space. However, its limitation lies in its inability to account for the *distribution* of feedback patterns. It focuses on individual letter probabilities rather than the overall information content of a guess. As the game progresses and the set of `possible_words` shrinks, positional frequency alone becomes less discriminative, leading to less efficient elimination of possibilities compared to an information-theoretic approach that considers the entire feedback landscape.

### 3. Greedy Solver
*   **Performance:** The Greedy Solver exhibited comparable performance to the Diversity Solver, with an average of 4.84 guesses, 7 hard losses, and a Smart Metric Score of 74.84.
*   **Theoretical Insight:** The Greedy Solver's heuristic aims to maximize the number of unique letters in a guess that are present in the current `possible_words` set, effectively trying to "hit" as many common letters as possible. While this approach is intuitive and aims for broad elimination, it does not necessarily lead to the most efficient reduction of the search space. A greedy choice might introduce many common letters, but if the feedback from that guess does not effectively partition the remaining `possible_words`, it can lead to suboptimal paths. For instance, a word with many high-frequency letters might not be the best choice if those letters are already highly constrained or if the word itself doesn't help distinguish between a few very similar remaining words. This can result in more guesses and a higher chance of hard losses compared to a strategy that explicitly optimizes for information gain.

### 4. Diversity Solver
*   **Performance:** This solver performed the worst among the tested strategies, with the highest average guesses (4.96), the most hard losses (7), and the highest (worst) Smart Metric Score (74.96).
*   **Theoretical Insight:** The Diversity Solver's strategy attempts to combine positional frequency with a heuristic that encourages the use of "new" or "diverse" letters not yet revealed. The underlying hypothesis is that by exploring a broader range of letters, the solver can more quickly narrow down the possibilities. However, the empirical results suggest that its current implementation or weighting scheme is suboptimal. It is possible that the diversity bonus sometimes leads to guesses that are too exploratory, sacrificing immediate information gain for broader coverage that doesn't always pay off. If a diverse guess doesn't effectively partition the `possible_words` set, it can lead to wasted turns. The higher average guesses and hard losses indicate that this strategy, as currently implemented, struggles to efficiently converge on the secret word, potentially due to an imbalance between exploration (diversity) and exploitation (information gain). Further refinement of its heuristic, particularly the balance between positional frequency, diversity bonuses, and penalties for used letters, would be necessary to improve its competitiveness.

## Conclusion and Recommendations

The empirical analysis unequivocally demonstrates that the **Information Theory Solver** is the most effective strategy for solving Wordle, achieving superior performance in terms of average guesses and hard losses. This validates the theoretical premise that maximizing information gain is the optimal approach for this type of combinatorial search problem.

For future research and development, the following recommendations are made:
1.  **Prioritize Information Theory:** Further optimization efforts should focus on refining the Information Theory Solver. This could involve optimizing the calculation of information gain (e.g., using pre-computed tables for common feedback patterns) or exploring hybrid approaches that use information theory for initial guesses and switch to a simpler heuristic for very small `possible_words` sets.
2.  **Heuristic Refinement:** While the other solvers performed worse, their underlying heuristics might still hold value in specific contexts or as components of a hybrid strategy. For instance, the Diversity Solver's concept of exploring new letters could be integrated into an information-theoretic framework, but with a more carefully tuned weighting that ensures it contributes to overall information gain rather than detracting from it.
3.  **Robustness Testing:** All solvers were tested with a fixed random seed. Future work should include more extensive robustness testing across a wider range of random seeds and potentially different subsets of secret words to ensure the observed performance is not an artifact of the specific test set.

The current findings provide a clear understanding of the relative strengths and weaknesses of different Wordle solver strategies, establishing a strong foundation for continued research in this domain.
