import math
import time
from collections import deque
import random
import logging
from decimal import Decimal, getcontext # Added for high-precision arithmetic

# Configure logging for the random seed
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Define the search range constants
LOWER_BOUND = 236 * (10**19) # Approximately 2.36 * 10^21
UPPER_BOUND = 10**300

# Set decimal precision for high-magnitude calculations
getcontext().prec = 500

def collatz_sequence_length(n):
    """
    Calculates the length of the Collatz sequence for a given integer n.
    """
    steps = 0
    while n > 1:
        if n % 2 == 0:
            n = n // 2
        else:
            n = (3 * n + 1) // 2
        steps += 1
    return steps

def get_collatz_metrics(n: int) -> tuple[int, int]:
    """
    Calculates both the total length and the number of odd steps in the Collatz sequence
    for a given integer n in a single traversal.

    Args:
        n (int): The starting number for the Collatz sequence.

    Returns:
        tuple[int, int]: A tuple containing (total_steps, odd_steps).
                         Returns (0, 0) if n <= 1.
    """
    if n <= 1:
        return 0, 0

    total_steps = 0
    odd_steps = 0
    current_n = n

    while current_n > 1:
        if current_n % 2 != 0:
            odd_steps += 1
            current_n = (3 * current_n + 1) // 2
        else:
            current_n = current_n // 2
        total_steps += 1
    
    return total_steps, odd_steps

def calculate_gamma(n, sequence_length):
    """
    Calculates the Gamma value: Length of Collatz Sequence / Ln(N)
    Uses decimal.Decimal for high-precision logarithm calculation.
    """
    if n <= 1:
        return Decimal(0) # Return Decimal 0 for consistency
    
    # Convert n to Decimal for high-precision logarithm
    n_decimal = Decimal(n)
    
    # Calculate natural logarithm using Decimal's ln() method
    log_n = n_decimal.ln()
    
    # Ensure sequence_length is also Decimal for division
    return Decimal(sequence_length) / log_n

def inverse_collatz_climber(start_n=None, time_limit=60):
    """
    Implements the Inverse Collatz Climber strategy to find high-gamma numbers.
    This strategy explores numbers by reversing Collatz steps.
    
    Args:
        start_n (int, optional): An optional starting point for the search.
                                 If None, a default starting point within the
                                 LOWER_BOUND will be chosen.
        time_limit (int): The maximum time in seconds allowed for the search.
    Returns:
        tuple: A tuple containing the best candidate number (n) and its gamma value.
    """
    start_time = time.time()
    
    best_n = 0
    best_gamma = 0.0

    current_candidates = deque() # Use deque for efficient appends and pops

    # Diversify initial candidates
    initial_seeds = []
    if start_n is not None and start_n > LOWER_BOUND:
        initial_seeds.append(start_n)
    else:
        # Generate a few diverse starting points around LOWER_BOUND
        initial_seeds.append(LOWER_BOUND + 1)
        initial_seeds.append(LOWER_BOUND + 3)
        initial_seeds.append(LOWER_BOUND + 5)
        
        # Add some numbers that are 2^k - 1 near the lower bound
        p_near_lower = math.ceil(math.log2(LOWER_BOUND))
        if (1 << p_near_lower) - 1 > LOWER_BOUND and (1 << p_near_lower) - 1 < UPPER_BOUND:
            initial_seeds.append((1 << p_near_lower) - 1)
        if (1 << (p_near_lower + 1)) - 1 > LOWER_BOUND and (1 << (p_near_lower + 1)) - 1 < UPPER_BOUND:
            initial_seeds.append((1 << (p_near_lower + 1)) - 1)

    for seed in initial_seeds:
        if LOWER_BOUND < seed < UPPER_BOUND:
            current_candidates.append(seed)

    visited = set()
    reseeded_from = set()

    while time.time() - start_time < time_limit:
        if not current_candidates:
            # If candidates run out, try to re-seed from the current best_n
            if best_n != 0 and best_n not in reseeded_from:
                reseeded_from.add(best_n)
                # Generate inverse Collatz steps from best_n
                n_inv1_best = best_n * 2
                if n_inv1_best < UPPER_BOUND and n_inv1_best not in visited:
                    current_candidates.append(n_inv1_best)
                
                if (2 * best_n - 1) % 3 == 0:
                    n_inv2_best = (2 * best_n - 1) // 3
                    if n_inv2_best % 2 == 1 and n_inv2_best > 1 and n_inv2_best < UPPER_BOUND and n_inv2_best not in visited:
                        current_candidates.append(n_inv2_best)
                
                # If re-seeding from best_n still didn't add anything,
                # try a more aggressive re-seeding with random numbers.
                if not current_candidates:
                    attempts = 0
                    max_attempts = 10 # Limit attempts to avoid infinite loop if range is exhausted
                    while attempts < max_attempts:
                        # Generate a new random number within the range
                        # and ensure it's odd and not visited.
                        new_random_seed = random.randint(LOWER_BOUND + 1, UPPER_BOUND - 1)
                        if new_random_seed % 2 == 0: # Ensure it's odd for better inverse steps
                            new_random_seed += 1
                        
                        if LOWER_BOUND < new_random_seed < UPPER_BOUND and new_random_seed not in visited:
                            current_candidates.append(new_random_seed)
                            break # Found a valid random seed, break from inner loop
                        attempts += 1
                    
                    if not current_candidates: # If after max_attempts, still no candidates
                        break # Truly stuck
            else: # No candidates and no best_n to re-seed from, or already re-seeded from current best_n
                break

        n = current_candidates.popleft() # Use popleft for deque

        if n in visited or n >= UPPER_BOUND:
            continue
        
        visited.add(n)

        if LOWER_BOUND < n < UPPER_BOUND:
            seq_len = collatz_sequence_length(n)
            gamma = calculate_gamma(n, seq_len)

            if gamma > best_gamma:
                best_gamma = gamma
                best_n = n
        
        # Generate inverse Collatz steps
        # Prioritize adding inverse steps that are odd (from (2n-1)/3)
        # to the front of the queue to encourage deeper exploration of "interesting" paths.

        # Inverse step 2: (2n - 1) / 3 (must be odd and > 1)
        if (2 * n - 1) % 3 == 0:
            n_inv2 = (2 * n - 1) // 3
            if n_inv2 % 2 == 1 and n_inv2 > 1 and n_inv2 < UPPER_BOUND and n_inv2 not in visited:
                current_candidates.appendleft(n_inv2) # Add to front for depth-first tendency

        # Inverse step 1: n * 2
        n_inv1 = n * 2
        if n_inv1 < UPPER_BOUND and n_inv1 not in visited:
            current_candidates.append(n_inv1) # Add to end for breadth-first tendency
    
    return best_n, best_gamma

def inverse_collatz_local_optimizer(start_n, time_limit):
    """
    Performs localized, intensive optimization around a starting number (seed)
    using inverse Collatz steps. It explores a "neighborhood" of numbers
    generated by reversing Collatz operations, aiming to find a candidate
    with a higher Gamma value within a specified time limit.

    Args:
        start_n (int): The seed number from which to start local optimization.
                       This number is typically generated by a global exploration phase.
        time_limit (int): The maximum time in seconds allowed for this local search phase.

    Returns:
        tuple: A tuple containing the best candidate number (n) and its gamma value
               found during the local optimization.
    """
    start_time = time.time()
    
    best_n = start_n
    # Calculate initial gamma for start_n if it's valid
    if LOWER_BOUND < start_n < UPPER_BOUND:
        best_gamma = calculate_gamma(start_n, collatz_sequence_length(start_n))
    else:
        best_gamma = Decimal(0) # If start_n is out of bounds, its gamma is 0 for this context

    current_candidates = deque()
    visited = set()

    if LOWER_BOUND < start_n < UPPER_BOUND:
        current_candidates.append(start_n)
        visited.add(start_n)

    while time.time() - start_time < time_limit and current_candidates:
        n = current_candidates.popleft()

        # Recalculate gamma for the current n if it hasn't been done or if it's a new best
        # This check is important if start_n was out of bounds initially but inverse steps bring it in.
        if LOWER_BOUND < n < UPPER_BOUND:
            seq_len = collatz_sequence_length(n)
            gamma = calculate_gamma(n, seq_len)

            if gamma > best_gamma:
                best_gamma = gamma
                best_n = n
        
        # Generate inverse Collatz steps
        # Inverse step 1: n * 2 (inverse of even step)
        n_inv1 = n * 2
        if LOWER_BOUND < n_inv1 < UPPER_BOUND and n_inv1 not in visited:
            current_candidates.append(n_inv1)
            visited.add(n_inv1)

        # Inverse step 2: (2n - 1) // 3 (inverse of odd step)
        # Conditions: (2n - 1) must be divisible by 3, and n_inv2 must be odd and > 1.
        if (2 * n - 1) % 3 == 0:
            n_inv2 = (2 * n - 1) // 3
            if n_inv2 % 2 == 1 and n_inv2 > 1 and LOWER_BOUND < n_inv2 < UPPER_BOUND and n_inv2 not in visited:
                current_candidates.append(n_inv2)
                visited.add(n_inv2)
    
    return best_n, best_gamma

def mersenne_proth_generator(start_n=None, time_limit=60, random_mode=False, seed=None):
    """
    Implements the Mersenne & Proth Generator strategy with an optional
    "Randomized Deep Search" mode.

    In default mode (random_mode=False), it performs a linear scan for
    Mersenne-like and Proth-like numbers.

    In randomized mode (random_mode=True), it selects random exponents 'p'
    and multipliers 'k' to sample the high-magnitude research space,
    adhering to the Proth number form N = k * 2^p + 1 or Mersenne form N = 2^p - 1.
    It applies a residue heuristic (N % 6 == 1 or N % 6 == 5) to filter candidates.

    Args:
        start_n (int, optional): An optional starting point for the search.
                                 Only used in linear scan mode.
        time_limit (int): The maximum time in seconds allowed for the search.
        random_mode (bool): If True, activates the randomized deep search.
        seed (int, optional): A seed for the random number generator to ensure replicability.

    Yields:
        int: An integer `n` that is a candidate for a high gamma value.
    """
    start_time = time.time()

    if seed is not None:
        random.seed(seed)
        logging.info(f"Random seed set to: {seed}")
    else:
        # Generate a seed if not provided, and log it for replicability
        seed = random.randint(0, 2**32 - 1)
        random.seed(seed)
        logging.info(f"Random seed generated and set to: {seed}")

    if random_mode:
        # --- Randomized Deep Search Mode ---
        # Derive bounds for p and k based on LOWER_BOUND and UPPER_BOUND
        # N = k * 2^p + 1
        # LOWER_BOUND < k * 2^p + 1 < UPPER_BOUND
        # (LOWER_BOUND - 1) / 2^p < k < (UPPER_BOUND - 1) / 2^p

        # Max p: when k=1, 2^p approx UPPER_BOUND => p_max approx log2(UPPER_BOUND)
        # Min p: when k is max (e.g., k approx 2^p), 2^p approx sqrt(UPPER_BOUND)
        # A simpler approach for p_min: 2^p must be at least 2 (p >= 1)
        # And k*2^p must be > LOWER_BOUND.
        # Smallest p such that 2^p > (LOWER_BOUND - 1) / MAX_K_GUESS
        # Let's assume k can be up to 2^p for Proth numbers, so k_max_effective is related to 2^p
        # For N = k * 2^p + 1, if k is small (e.g., 1), p can be large.
        # If p is small, k must be large.

        # Max exponent p: log2(UPPER_BOUND - 1)
        # Min exponent p: log2(LOWER_BOUND - 1) - log2(MAX_K_FOR_LOWER_BOUND)
        # A safe lower bound for p is 1 (2^1 = 2)
        # A safe upper bound for p is math.floor(math.log2(UPPER_BOUND - 1))
        
        # For N = k * 2^p + 1
        # p_min_val: Smallest p such that 2^p is not too small.
        # If k=1, then 2^p > LOWER_BOUND, so p > log2(LOWER_BOUND)
        p_min_val = math.ceil(math.log2(LOWER_BOUND)) # Ensures 2^p is large enough for k=1
        p_max_val = math.floor(math.log2(UPPER_BOUND - 1)) # Ensures 2^p doesn't exceed UPPER_BOUND even for k=1

        # Ensure p_min_val is at least 1
        if p_min_val < 1:
            p_min_val = 1
        
        # Ensure p_max_val is reasonable, e.g., not negative if UPPER_BOUND is tiny
        if p_max_val < p_min_val:
            p_max_val = p_min_val + 1 # Ensure a range for p

        logging.info(f"Randomized search p range: [{p_min_val}, {p_max_val}]")

        while time.time() - start_time < time_limit:
            # Randomly select p
            p = random.randint(p_min_val, p_max_val)

            # Calculate bounds for k based on the chosen p
            # k_lower_bound = (LOWER_BOUND - 1) / 2^p
            # k_upper_bound = (UPPER_BOUND - 1) / 2^p
            
            pow2_p = (1 << p) # 2^p

            # k must be odd for Proth numbers (k * 2^p + 1)
            # k must be > 0
            k_min_for_p = math.ceil((LOWER_BOUND - 1) / pow2_p)
            k_max_for_p = math.floor((UPPER_BOUND - 1) / pow2_p)

            # Ensure k_min_for_p is at least 1 and odd
            if k_min_for_p < 1:
                k_min_for_p = 1
            if k_min_for_p % 2 == 0:
                k_min_for_p += 1
            
            # Ensure k_max_for_p is odd
            if k_max_for_p % 2 == 0:
                k_max_for_p -= 1
            
            # If k_min_for_p > k_max_for_p, this p cannot generate valid numbers
            if k_min_for_p > k_max_for_p:
                continue # Try another p

            # Randomly select k (must be odd)
            # We need to pick an odd number in the range [k_min_for_p, k_max_for_p]
            # Generate a random number in the range and adjust to be odd.
            # This is a bit tricky if the range is small or only contains even numbers.
            # A more uniform way would be to generate a random number in (k_min_for_p // 2, k_max_for_p // 2)
            # and then multiply by 2 and add 1.
            
            # Let's try a simpler approach first:
            k_candidate = random.randint(k_min_for_p, k_max_for_p)
            if k_candidate % 2 == 0:
                # If even, try k_candidate + 1 or k_candidate - 1
                if k_candidate + 1 <= k_max_for_p:
                    k = k_candidate + 1
                elif k_candidate - 1 >= k_min_for_p:
                    k = k_candidate - 1
                else:
                    continue # No valid odd k in this narrow range, try another p
            else:
                k = k_candidate

            # Generate N = k * 2^p + 1
            n_candidate = k * pow2_p + 1

            # Apply residue heuristic: N % 6 == 1 or N % 6 == 5
            # This is equivalent to (k * 2^p + 1) % 6 == 1 or 5
            # (k * 2^p + 1) % 6
            # If p >= 2, 2^p % 6 is 4 (e.g., 2^2=4, 2^3=8%6=2, 2^4=16%6=4, 2^5=32%6=2)
            # 2^p % 6 is 4 if p is even and >= 2
            # 2^p % 6 is 2 if p is odd and >= 1
            
            # Case 1: p = 1 (2^1 = 2)
            # N = k * 2 + 1. Since k is odd, k=2m+1. N = (2m+1)*2 + 1 = 4m + 2 + 1 = 4m + 3.
            # N % 6: (4m+3)%6. If m=0, N=3. If m=1, N=7. If m=2, N=11. If m=3, N=15.
            # N % 6 can be 3 or 5.
            # For p=1, N % 6 == 3 or 5. We want 1 or 5. So only N % 6 == 5 is valid.
            
            # Case 2: p >= 2
            # If p is even (e.g., p=2, 4, ...), 2^p % 6 = 4
            # N % 6 = (k * 4 + 1) % 6. Since k is odd, k=2m+1.
            # N % 6 = ((2m+1) * 4 + 1) % 6 = (8m + 4 + 1) % 6 = (8m + 5) % 6
            # N % 6 = (2m + 5) % 6.
            # If m=0, N%6=5. If m=1, N%6=7%6=1. If m=2, N%6=9%6=3.
            # So for even p >= 2, N % 6 can be 1, 3, or 5. We want 1 or 5.
            
            # If p is odd (e.g., p=3, 5, ...), 2^p % 6 = 2
            # N % 6 = (k * 2 + 1) % 6. Since k is odd, k=2m+1.
            # N % 6 = ((2m+1) * 2 + 1) % 6 = (4m + 2 + 1) % 6 = (4m + 3) % 6
            # N % 6 = (4m + 3) % 6.
            # If m=0, N%6=3. If m=1, N%6=7%6=1. If m=2, N%6=11%6=5.
            # So for odd p >= 3, N % 6 can be 1, 3, or 5. We want 1 or 5.

            # Simplified check: N % 6 == 1 or N % 6 == 5
            if LOWER_BOUND < n_candidate < UPPER_BOUND and (n_candidate % 6 == 1 or n_candidate % 6 == 5):
                yield n_candidate

    else:
        # --- Original Linear Scan Mode ---
        # --- Mersenne Number State ---
        p_mersenne = math.ceil(math.log2(LOWER_BOUND + 1))
        if p_mersenne < 2:
            p_mersenne = 2
        mersenne_exhausted = False

        # --- Simple Proth Number State (2^p + 1) ---
        p_proth_simple = math.ceil(math.log2(LOWER_BOUND - 1))
        if p_proth_simple < 1:
            p_proth_simple = 1
        simple_proth_exhausted = False

        # --- General Proth Number State (k * 2^p + 1) ---
        n_exp_general = math.ceil(math.log2((LOWER_BOUND - 1) / 3))
        if n_exp_general < 1:
            n_exp_general = 1
        
        k_tracker = 1 
        general_proth_exhausted = False
        
        generators = deque([
            "mersenne",
            "simple_proth",
            "general_proth"
        ])

        try:
            while time.time() - start_time < time_limit:
                if mersenne_exhausted and simple_proth_exhausted and general_proth_exhausted:
                    break

                if not generators: 
                    if not mersenne_exhausted: 
                        generators.append("mersenne")
                    if not simple_proth_exhausted: 
                        generators.append("simple_proth")
                    if not general_proth_exhausted: 
                        generators.append("general_proth")
                    if not generators: 
                        break

                current_generator = generators.popleft()

                if current_generator == "mersenne" and not mersenne_exhausted:
                    n_mersenne = (1 << p_mersenne) - 1
                    if n_mersenne < UPPER_BOUND:
                        if LOWER_BOUND < n_mersenne and p_mersenne % 2 == 1: # p must be odd for n % 6 == 1
                            yield n_mersenne
                        p_mersenne += 1
                        generators.append("mersenne")
                    else:
                        mersenne_exhausted = True

                elif current_generator == "simple_proth" and not simple_proth_exhausted:
                    n_proth_simple = (1 << p_proth_simple) + 1
                    if n_proth_simple < UPPER_BOUND:
                        if LOWER_BOUND < n_proth_simple and p_proth_simple % 2 == 0: # p must be even for n % 6 == 5
                            yield n_proth_simple
                        p_proth_simple += 1
                        generators.append("simple_proth")
                    else:
                        simple_proth_exhausted = True

                elif current_generator == "general_proth" and not general_proth_exhausted:
                    pow2_p = (1 << n_exp_general)
                    batch_count = 0
                    MAX_BATCH = 100 
                    
                    valid_candidates_found = False

                    while batch_count < MAX_BATCH:
                        current_k = k_tracker
                        
                        if current_k % 2 == 0:
                            current_k += 1
                            k_tracker = current_k

                        p_is_even = (n_exp_general % 2 == 0)
                        k_mod_6 = current_k % 6
                        
                        is_valid_residue = False
                        if p_is_even:
                            if k_mod_6 == 1 or k_mod_6 == 3: 
                                is_valid_residue = True
                        else:
                            if k_mod_6 == 3 or k_mod_6 == 5: 
                                is_valid_residue = True
                        
                        if is_valid_residue:
                            n_candidate = current_k * pow2_p + 1
                            
                            if n_candidate >= UPPER_BOUND:
                                n_exp_general += 1
                                k_tracker = 1
                                valid_candidates_found = True
                                break
                            
                            if n_candidate > LOWER_BOUND:
                                if current_k < pow2_p:
                                    yield n_candidate
                                else:
                                    n_exp_general += 1
                                    k_tracker = 1
                                    valid_candidates_found = True
                                    break
                                    
                            batch_count += 1
                        
                        k_tracker += 2
                    
                    if batch_count > 0 or valid_candidates_found:
                         generators.append("general_proth")
                    elif (1 * (1 << n_exp_general) + 1) >= UPPER_BOUND:
                         general_proth_exhausted = True
                    else:
                         generators.append("general_proth")

        except Exception as e:
            print(f"An unexpected error occurred in mersenne_proth_generator: {e}")
        
        # A generator function does not return a value, it yields.
        # The caller is responsible for processing the yielded values.
        pass


def congruence_class_sifting(start_n=None, time_limit=60):
    """
    Implements the Congruence Class Sifting strategy to find high-gamma numbers.
    This strategy leverages modular arithmetic to identify numbers belonging
    to congruence classes known to produce longer sequences.

    Args:
        start_n (int, optional): An optional starting point for the search.
                                 If None, a default starting point within the
                                 LOWER_BOUND will be chosen.
        time_limit (int): The maximum time in seconds allowed for the search.

    Returns:
        tuple: A tuple containing the best candidate number (n) and its gamma value.
    """
    start_time = time.time()
    
    best_n = 0
    best_gamma = 0.0

    # Initialize search with a number within the valid range
    # If start_n is provided, use it, otherwise pick a reasonable starting point
    if start_n is None or start_n < LOWER_BOUND:
        current_n = LOWER_BOUND + 1
    else:
        current_n = start_n

    # Strategy 1: Iterate numbers of the form 6k + 1
    # These numbers are odd and often lead to longer sequences.
    # We need to find a starting k such that 6k + 1 >= LOWER_BOUND
    k_start = (LOWER_BOUND - 1) // 6
    if (LOWER_BOUND - 1) % 6 != 0:
        k_start += 1 # Ensure 6k+1 is >= LOWER_BOUND

    k = k_start
    while time.time() - start_time < time_limit:
        n_candidate = 6 * k + 1

        if n_candidate >= UPPER_BOUND:
            break # Exceeded upper bound

        if LOWER_BOUND < n_candidate < UPPER_BOUND:
            seq_len = collatz_sequence_length(n_candidate)
            gamma = calculate_gamma(n_candidate, seq_len)

            if gamma > best_gamma:
                best_gamma = gamma
                best_n = n_candidate
        
        k += 1

    # Strategy 2: Numbers of the form 2^p * m - 1 for small odd m
    # These numbers can sometimes have interesting Collatz properties.
    # Let's try m = 3, 5, 7
    for m_val in [3, 5, 7]:
        if time.time() - start_time >= time_limit:
            break

        # Find a suitable starting exponent p such that 2^p * m - 1 >= LOWER_BOUND
        p_start = math.ceil(math.log2((LOWER_BOUND + 1) / m_val))
        if p_start < 1:
            p_start = 1

        p = p_start
        while time.time() - start_time < time_limit:
            n_candidate = (1 << p) * m_val - 1

            if n_candidate >= UPPER_BOUND:
                break
            
            if LOWER_BOUND < n_candidate < UPPER_BOUND:
                seq_len = collatz_sequence_length(n_candidate)
                gamma = calculate_gamma(n_candidate, seq_len)

                if gamma > best_gamma:
                    best_gamma = gamma
                    best_n = n_candidate
            
            p += 1

    return best_n, best_gamma # Added return statement

def dyadic_rational_approximation(start_n=None, time_limit=60):
    """
    Implements the Dyadic Rational Approximation strategy to find high-gamma numbers.
    This strategy investigates numbers whose logarithmic properties might correlate
    with high gamma values, often by constructing numbers related to powers of 2 and 3.

    Args:
        start_n (int, optional): An optional starting point for the search.
                                 If None, a default starting point within the
                                 LOWER_BOUND will be chosen.
        time_limit (int): The maximum time in seconds allowed for the search.

    Returns:
        tuple: A tuple containing the best candidate number (n) and its gamma value.
    """
    start_time = time.time()
    
    best_n = 0
    best_gamma = 0.0

    # Initialize search with a number within the valid range
    # If start_n is provided, use it, otherwise pick a reasonable starting point
    if start_n is None or start_n < LOWER_BOUND:
        current_n = LOWER_BOUND + 1
    else:
        current_n = start_n

    # Strategy: Explore numbers of the form (2^a - 1) / 3^b or similar
    # These forms are often related to the inverse Collatz process or numbers
    # that quickly reach large values before reducing.

    # Let's iterate through powers of 2 and 3 to construct candidates.
    # We need to ensure the numbers are within the LOWER_BOUND and UPPER_BOUND.

    # Iterate 'a' for powers of 2
    # Find a suitable starting exponent 'a' for 2^a
    a_start = math.ceil(math.log2(LOWER_BOUND))
    if a_start < 1:
        a_start = 1

    a = a_start
    while time.time() - start_time < time_limit:
        pow2_a = (1 << a) # 2^a

        # Iterate 'b' for powers of 3
        # Find a suitable starting exponent 'b' for 3^b
        # We want 3^b to be relatively small compared to 2^a to keep n large
        b_start = 1 # Start with 3^1
        
        b = b_start
        while time.time() - start_time < time_limit:
            pow3_b = 3**b

            # Candidate 1: Numbers of the form (2^a - 1) / 3^b
            # This is a simplification, focusing on numbers that might be
            # "close" to a power of 2 after some 3n+1 steps.
            if pow2_a > pow3_b and (pow2_a - 1) % pow3_b == 0:
                n_candidate = (pow2_a - 1) // pow3_b
                
                if LOWER_BOUND < n_candidate < UPPER_BOUND:
                    seq_len = collatz_sequence_length(n_candidate)
                    gamma = calculate_gamma(n_candidate, seq_len)

                    if gamma > best_gamma:
                        best_gamma = gamma
                        best_n = n_candidate
            
            # Candidate 2: Numbers of the form (2^a + 1) / 3^b
            if pow2_a > pow3_b and (pow2_a + 1) % pow3_b == 0:
                n_candidate = (pow2_a + 1) // pow3_b
                
                if LOWER_BOUND < n_candidate < UPPER_BOUND:
                    seq_len = collatz_sequence_length(n_candidate)
                    gamma = calculate_gamma(n_candidate, seq_len)

                    if gamma > best_gamma:
                        best_gamma = gamma
                        best_n = n_candidate

            # Candidate 3: Numbers of the form 2^a * 3^b + 1
            n_candidate_prod = pow2_a * pow3_b + 1
            if LOWER_BOUND < n_candidate_prod < UPPER_BOUND:
                seq_len = collatz_sequence_length(n_candidate_prod)
                gamma = calculate_gamma(n_candidate_prod, seq_len)

                if gamma > best_gamma:
                    best_gamma = gamma
                    best_n = n_candidate_prod

            # Increment b, but ensure it doesn't grow too large too quickly
            # to avoid excessively small n_candidate or exceeding time limit.
            # Heuristic: Limit b such that 3^b is not much larger than 2^a
            if pow3_b * 3 > pow2_a * 100: # Arbitrary heuristic to limit b's growth
                break
            b += 1
        
        # Increment a
        # If 2^a is already very large, subsequent 2^(a+1) might exceed UPPER_BOUND quickly
        if pow2_a * 2 >= UPPER_BOUND:
            break
        a += 1

    return best_n, best_gamma # Added return statement

def _check_overall_timeout(overall_start_time, time_limit, min_time_slice=0.01):
    """
    Helper function to check if the overall time limit has been exceeded.
    Includes a small buffer to account for floating point inaccuracies and
    ensure enough time for at least one more minimal operation.
    """
    time_elapsed = time.time() - overall_start_time
    return time_elapsed >= time_limit - min_time_slice

def hybrid_collatz_strategy(time_limit=60):
    """
    Implements a hybrid Collatz search strategy combining randomized teleportation
    with localized, intensive optimization.

    The strategy operates in an interleaved loop:
    1. Teleportation Phase: Generates a new N_seed using a randomized generator.
    2. Local Optimization Phase: Performs a time-boxed search around N_seed
       using inverse Collatz steps.
    The best candidate found across all phases is tracked and returned within
    the overall time limit.

    Args:
        time_limit (int): The maximum time in seconds allowed for the entire strategy.

    Returns:
        tuple: A tuple containing the best candidate number (n) and its gamma value.
    """
    logging.info(f"Starting hybrid_collatz_strategy with time_limit={time_limit} seconds.")
    overall_start_time = time.time()
    best_n = 0
    best_gamma = Decimal(0)

    # Generate a seed for the randomized generator to ensure replicability of its sequence
    # within this specific run of the hybrid strategy.
    teleport_gen_run_seed = random.randint(0, 2**32 - 1)
    logging.info(f"Hybrid strategy random generator seed: {teleport_gen_run_seed}")

    # Hardcoded time allocation ratios for each sub-phase within an iteration.
    # These values could be made configurable for future tuning.
    TELEPORTATION_BUDGET_RATIO = Decimal('0.25') # 25% of remaining time for teleportation
    LOCAL_OPT_BUDGET_RATIO = Decimal('0.75')    # 75% of remaining time for local optimization
    MIN_ITERATION_TIME_SLICE = 0.1 # Minimum time in seconds required to attempt an iteration

    while not _check_overall_timeout(overall_start_time, time_limit, MIN_ITERATION_TIME_SLICE):
        time_elapsed = time.time() - overall_start_time
        time_remaining = time_limit - time_elapsed

        # Calculate dynamic sub-budgets for this iteration
        time_remaining_decimal = Decimal(str(time_remaining)) # Convert float to Decimal for high-precision arithmetic
        teleportation_sub_budget = float(time_remaining_decimal * TELEPORTATION_BUDGET_RATIO)
        local_opt_sub_budget = float(time_remaining_decimal * LOCAL_OPT_BUDGET_RATIO)

        if teleportation_sub_budget < MIN_ITERATION_TIME_SLICE or local_opt_sub_budget < MIN_ITERATION_TIME_SLICE:
            logging.info(f"Insufficient time remaining ({time_remaining:.2f}s) for a meaningful iteration. Terminating hybrid strategy.")
            break

        # --- Teleportation Phase ---
        # Re-initialize the generator for each iteration to pass the new time_limit.
        # The generator will run for its allocated sub-budget and yield the first candidate it finds.
        teleport_gen_instance = mersenne_proth_generator(
            random_mode=True,
            time_limit=teleportation_sub_budget,
            seed=teleport_gen_run_seed # Use the same seed for consistent sequence within this run
        )
        
        N_seed = next(teleport_gen_instance, None)

        if N_seed is None:
            logging.info("Teleportation generator yielded no new candidate within its budget. Terminating hybrid strategy.")
            break
        
        # --- Local Optimization Phase ---
        N_local_best, Gamma_local_best = inverse_collatz_local_optimizer(N_seed, local_opt_sub_budget)

        # --- Update Global Best ---
        if Gamma_local_best > best_gamma:
            best_gamma = Gamma_local_best
            best_n = N_local_best
            logging.info(f"New best found: n={best_n}, gamma={best_gamma:.10f} (elapsed: {time.time() - overall_start_time:.2f}s)")
    
    logging.info(f"Hybrid strategy finished. Best found: n={best_n}, gamma={best_gamma:.10f})")
    return best_n, best_gamma
