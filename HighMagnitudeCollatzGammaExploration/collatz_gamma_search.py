
import math
import time
import json
import os
import random
import tempfile
from decimal import Decimal, getcontext, ROUND_FLOOR, ROUND_CEILING

def exact_huge_int(log_value_decimal, operation_type, precision=1000):
    """
    Calculates exp(log_value_decimal) with high precision and then performs
    either floor or ceiling operation, returning an arbitrary-precision integer.
    
    Leverages raw integer arithmetic (Taylor series and binary exponentiation)
    to eliminate float coercion and strictly adhere to integer-only constraints.

    Args:
        log_value_decimal (Decimal): The input log value as a Decimal object.
        operation_type (str): 'floor' or 'ceil'.
        precision (int): Used as a baseline to define the internal Decimal parsing
                         context to prevent scientific notation string truncation.

    Returns:
        int: The precisely floored or ceiled integer result.
    """
    if not isinstance(log_value_decimal, Decimal):
        raise TypeError("log_value_decimal must be a Decimal object.")
    if operation_type not in ('floor', 'ceil'):
        raise ValueError("operation_type must be 'floor' or 'ceil'.")

    original_prec = getcontext().prec # Store original precision
    try:
        # Use a high number of fractional bits for integer scaling.
        # P=4000 bits gives ~1204 decimal digits of precision, safely covering 10^300.
        P = 4000 
        
        # Ensure Decimal context can precisely compute the scaled fraction 
        # prior to dropping into pure integer math.
        getcontext().prec = max(precision, 1500)
        
        # Decompose log_value_decimal into integer (I) and fractional (F) parts.
        # Since log_value_decimal represents ln(N) for N >= 2, it is strictly positive.
        I = int(log_value_decimal)
        F_decimal = log_value_decimal - Decimal(I)
        
        # Scale the fractional part up to our integer bit-space
        F_int = int(F_decimal * Decimal(1 << P))
        
        # 1. Compute e^F * 2^P using Taylor series: sum (F_int^k / k!)
        term = 1 << P
        sum_f = term
        k = 1
        while term > 0:
            # Shift and scale, rounding to nearest to prevent progressive drift
            term = (term * F_int + (1 << (P - 1))) >> P
            term = (term + (k >> 1)) // k
            sum_f += term
            k += 1
            
        # 2. Compute e * 2^P using Taylor series (e^1)
        term = 1 << P
        e_int = term
        k = 1
        while term > 0:
            term = (term + (k >> 1)) // k
            e_int += term
            k += 1
            
        # 3. Compute e^I * 2^P via binary exponentiation by squaring
        res = 1 << P
        base = e_int
        exponent = I
        while exponent > 0:
            if exponent % 2 == 1:
                res = (res * base + (1 << (P - 1))) >> P
            base = (base * base + (1 << (P - 1))) >> P
            exponent //= 2
            
        # 4. Multiply e^I and e^F to get final scaled result: e^x * 2^P
        final_scaled = (res * sum_f + (1 << (P - 1))) >> P
        
        # 5. Extract true integer and leftover fractional components
        integer_part = final_scaled >> P
        frac = final_scaled & ((1 << P) - 1)
        
        # Apply a tolerance window to snap boundaries.
        # Max accumulated algorithmic error is ~2^1000.
        # A tolerance of 2^1500 absorbs any algorithmic noise while remaining 
        # mathematically invisible against the 2^4000 total bits (2^-2500 relative).
        tolerance = 1 << 1500 
        
        if frac < tolerance:
            has_fraction = False
        elif ((1 << P) - frac) < tolerance:
            integer_part += 1
            has_fraction = False
        else:
            has_fraction = True
            
        if operation_type == 'floor':
            return integer_part
        else: # operation_type == 'ceil'
            return integer_part + 1 if has_fraction else integer_part
            
    finally:
        getcontext().prec = original_prec # Restore original precision


def get_safe_random_odd(lower_bound, upper_bound):
    """
    Generates a random odd number within the specified bounds [lower_bound, upper_bound).
    Includes a validation check to prevent ValueError from random.randrange.
    If no valid odd number can be generated in the range, it returns the smallest
    possible odd number that is >= lower_bound. This fallback ensures an odd number
    is always returned, even if it's outside the strict [lower_bound, upper_bound) range,
    to prevent crashes. The calling heuristic should then re-validate this number
    against its own bounds.
    """
    effective_lower = lower_bound | 1 # Ensure the lower bound is odd

    if effective_lower < upper_bound:
        # If there's a valid range for randrange, use it
        return random.randrange(effective_lower, upper_bound, 2)
    else:
        # If effective_lower >= upper_bound, randrange would raise ValueError.
        # In this edge case, return effective_lower as a fallback.
        # This value might be >= upper_bound, but it prevents a crash.
        return effective_lower


# --- Configuration Constants ---
STATE_FILE = "best_candidate_state.json"
NUM_CANDIDATES_PER_RUN = 530000 # This might need to be dynamic later, but keep for now
MIN_LSB_ONES = 3  # Minimum number of '1's at the end of binary representation
MAX_LSB_ONES = 25 # Maximum number of '1's at the end of binary representation

# ATF Heuristic specific constants
ATF_TRAJECTORY_LENGTH = 15 # K in the problem description
ATF_ODD_RATIO = 0.7 # Target 70% odd steps in the trajectory

# LCP Heuristic specific constants
LCP_PERTURBATION_ATTEMPTS = 10 # Number of perturbation attempts per base candidate
LCP_BIT_FLIP_PROBABILITY = 0.4 # Probability of attempting a bit flip
LCP_PRIME_ADD_SUB_PROBABILITY = 0.3 # Probability of attempting prime add/subtract
LCP_BIT_SHIFT_PROBABILITY = 0.3 # Probability of attempting a bit shift
LCP_SMALL_PRIMES = [3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97, 101, 103, 107, 109, 113, 127, 131, 137, 139, 149, 151, 157, 163, 167, 173, 179, 181, 191, 193, 197, 199] # Small primes for perturbation

# AMB Heuristic specific constants
AMB_PERTURBATION_ATTEMPTS = 10 # Number of perturbation attempts per base candidate
AMB_LARGE_PRIMES = [101, 103, 107, 109, 113, 127, 131, 137, 139, 149, 151, 157, 163, 167, 173, 179, 181, 191, 193, 197, 199, 211, 223, 227, 229, 233, 239, 241, 251, 257, 263, 269, 271, 277, 281, 283, 293, 307, 311, 313, 317, 331, 337, 347, 349, 353, 359, 367, 373, 379, 383, 389, 397, 401, 409, 419, 421, 431, 433, 439, 443, 449, 457, 461, 463, 467, 479, 487, 491, 499, 503, 509, 521, 523, 541, 547, 557, 563, 569, 571, 577, 587, 593, 599, 601, 607, 613, 617, 619, 631, 641, 643, 647, 653, 659, 661, 673, 677, 683, 691, 701, 709, 719, 727, 733, 739, 743, 751, 757, 761, 769, 773, 787, 797, 809, 811, 821, 823, 827, 829, 839, 853, 857, 859, 863, 877, 881, 883, 887, 907, 911, 919, 929, 937, 941, 947, 953, 967, 971, 977, 983, 991, 997] # Larger primes for scaling
AMB_OFFSET_RANGE = (-1000, 1000) # Range for additive offset
AMB_BIT_SHIFT_RANGE = (1, 10) # Range for bit shift amount (S)

# EBA Heuristic specific constants
EBA_POPULATION_SIZE = 10 # Initial population size
EBA_SELECTION_PERCENTAGE = 0.5 # Top 50% of population retained
EBA_MUTATION_RATE = 0.1 # Probability of a bit mutation occurring per individual
EBA_BITS_TO_MUTATE = (1, 3) # Range of bits to randomly invert during mutation
EBA_MAX_GENERATIONS_PER_RUN = 1000 # Max generations to run if time limit not hit

# --- Collatz Functions ---

def collatz_sequence_length(n):
    """
    Calculates the length of the Collatz sequence for a given number n.
    Uses bitwise operations for efficiency in handling even numbers,
    preserving the original step counting logic where (3n+1)//2 is considered one step.
    """
    steps = 0
    if n <= 1:
        return 0 if n == 1 else steps

    # Optimization 1: Clear initial trailing zeros
    # Each division by 2 is one step.
    if n % 2 == 0:
        trailing_zeros = (n & -n).bit_length() - 1
        steps += trailing_zeros
        n >>= trailing_zeros

    while n > 1:
        # At this point, n must be odd.
        # Apply the (3n+1) operation. The result is always even.
        n = 3 * n + 1
        
        # Count all subsequent divisions by 2.
        # If n = X * 2^k, then k steps are taken to reach X.
        trailing_zeros = (n & -n).bit_length() - 1
        steps += trailing_zeros
        n >>= trailing_zeros
    return steps

def calculate_gamma(n, sequence_length, precision=1000):
    """
    Calculates the Gamma value: Length of Collatz Sequence / Ln(N)
    Uses Decimal for high-precision logarithmic calculation.
    """
    if n <= 1:
        return 0.0 # Gamma is undefined or 0 for n <= 1
    
    original_prec = getcontext().prec # Store original precision
    try:
        getcontext().prec = precision # Set high precision for this calculation
        decimal_n = Decimal(n)
        if decimal_n <= 1: # Re-check after Decimal conversion
            return 0.0
        
        decimal_log_n = decimal_n.ln()
        
        # Ensure sequence_length is also a Decimal for the division
        decimal_sequence_length = Decimal(sequence_length)
        
        decimal_gamma = decimal_sequence_length / decimal_log_n
        return float(decimal_gamma) # Convert back to float as per original return type
    finally:
        getcontext().prec = original_prec # Restore original precision

def simulate_collatz_steps(n_val, steps_to_simulate):
    """
    Helper function to simulate Collatz steps for a given number.
    Used for determining parity sequences.
    """
    temp_n = n_val
    for _ in range(steps_to_simulate):
        if temp_n % 2 == 0:
            temp_n //= 2
        else:
            temp_n = (3 * temp_n + 1) // 2
    return temp_n

def generate_search_sub_intervals(min_overall_n, max_overall_n, num_intervals):
    """
    Generates a list of distinct, non-overlapping magnitude sub-intervals
    within the given overall range [min_overall_n, max_overall_n].
    The intervals are distributed logarithmically.
    """
    if num_intervals <= 0:
        raise ValueError("Number of intervals must be positive.")
    if min_overall_n >= max_overall_n:
        raise ValueError("min_overall_n must be less than max_overall_n.")

    # Convert to log scale for even distribution across magnitudes using Decimal
    getcontext().prec = 1000 # Set high precision for interval calculations
    decimal_min_n = Decimal(min_overall_n)
    decimal_max_n = Decimal(max_overall_n)

    log_min = decimal_min_n.ln()
    log_max = decimal_max_n.ln()
    
    interval_log_size = (log_max - log_min) / Decimal(num_intervals)
    
    intervals = []
    for i in range(num_intervals):
        current_log_lower = log_min + Decimal(i) * interval_log_size
        current_log_upper = log_min + Decimal(i + 1) * interval_log_size
        
        lower_bound = exact_huge_int(current_log_lower, 'ceil')
        upper_bound = exact_huge_int(current_log_upper, 'floor')
        
        # Ensure bounds are within the overall range and are distinct
        lower_bound = max(lower_bound, min_overall_n)
        upper_bound = min(upper_bound, max_overall_n)

        # Adjust the lower bound of the current interval to be one greater than the upper bound of the previous
        # to ensure non-overlapping and continuous coverage.
        if intervals:
            lower_bound = max(lower_bound, intervals[-1][1] + 1)

        if lower_bound < upper_bound: # Only add valid intervals
            intervals.append((lower_bound, upper_bound))
            
    # Ensure the last interval reaches the max_overall_n
    if intervals and intervals[-1][1] < max_overall_n:
        last_lower, _ = intervals[-1]
        intervals[-1] = (last_lower, max_overall_n)
    elif not intervals and min_overall_n < max_overall_n: # Case where only one interval is possible
        intervals.append((min_overall_n, max_overall_n))

    return intervals

# --- State Management ---

def load_state():
    """
    Loads the best candidate state from a JSON file.
    Returns a dictionary with 'n', 'gamma', 'sequence_length', or initial values if file not found.
    """
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, 'r') as f:
            state = json.load(f)
            # Convert n back to int if stored as string
            state['n'] = int(state['n'])
            return state
    return {
        'n': 2, # Smallest valid n, will be quickly replaced
        'gamma': 0.0,
        'sequence_length': 0,
        'source_heuristic': 'initial_baseline'
    }

def save_state(best_n, best_gamma, best_sequence_length, source_heuristic):
    """
    Saves the best candidate state to a JSON file using atomic write.
    """
    state = {
        'n': str(best_n), # Store large integers as strings
        'gamma': best_gamma,
        'sequence_length': best_sequence_length,
        'source_heuristic': source_heuristic
    }
    # Use a temporary file for atomic write
    fd, temp_path = tempfile.mkstemp(dir=os.path.dirname(STATE_FILE))
    with os.fdopen(fd, 'w') as tmp_file:
        json.dump(state, tmp_file, indent=4)
    os.replace(temp_path, STATE_FILE)

# --- Constructive Modular Search (CMS) Heuristic ---

def generate_cms_candidate(lower_bound, upper_bound, min_lsb_ones, max_lsb_ones):
    """
    Generates a candidate number using the Constructive Modular Search heuristic.
    Focuses on numbers ending in a block of '1's in binary.
    """
    # Determine the number of bits for the target range
    min_bits = math.ceil(math.log2(lower_bound))
    max_bits = math.floor(math.log2(upper_bound))

    # Randomly choose k, the number of LSBs to be '1's
    # Ensure k is at least 1 to guarantee an odd number
    # Create a list of possible k values and their corresponding weights
    possible_k_values = list(range(max(1, min_lsb_ones), max_lsb_ones + 1))
    # Assign higher weights to larger k values (favoring longer LSB '1's sequences)
    weights = [k_val - max(1, min_lsb_ones) + 1 for k_val in possible_k_values]
    k = random.choices(possible_k_values, weights=weights, k=1)[0]
    
    # The LSB pattern is 2^k - 1 (e.g., for k=3, 111_2 = 7)
    lsb_pattern = (1 << k) - 1

    # We want to find n = m * 2^k + lsb_pattern such that lower_bound <= n <= upper_bound
    # So, lower_bound <= m * 2^k + lsb_pattern <= upper_bound
    # (lower_bound - lsb_pattern) / 2^k <= m <= (upper_bound - lsb_pattern) / 2^k

    min_m = (lower_bound - lsb_pattern) // (1 << k)
    max_m = (upper_bound - lsb_pattern) // (1 << k)

    # Ensure min_m is at least 1 to avoid m=0, which would result in just lsb_pattern
    min_m = max(1, min_m)

    if min_m > max_m:
        # This can happen if the range is too small or lsb_pattern is too large
                    # Fallback to a simple random odd number within the range
            return get_safe_random_odd(lower_bound, upper_bound)

        # Biased selection for m: favor ends of the range
    range_m_size = max_m - min_m + 1
    if range_m_size <= 0: # Handle cases where min_m > max_m after adjustments
        return get_safe_random_odd(lower_bound, upper_bound)

    # Define segments for biased selection
    lower_segment_max = min_m + int(range_m_size * 0.1)
    upper_segment_min = max_m - int(range_m_size * 0.1)

    # Ensure segments are valid and don't overlap incorrectly
    if lower_segment_max >= upper_segment_min: # If range is too small, just pick uniformly
        m = random.randint(min_m, max_m)
    else:
        choice_type = random.random()
        if choice_type < 0.2: # 20% chance for lower 10%
            m = random.randint(min_m, lower_segment_max)
        elif choice_type > 0.8: # 20% chance for upper 10%
            m = random.randint(upper_segment_min, max_m)
        else: # 60% chance for middle 80%
            m = random.randint(lower_segment_max + 1, upper_segment_min - 1)

    candidate_n = m * (1 << k) + lsb_pattern
    
    # Ensure the candidate is within bounds and is odd (lsb_pattern ensures odd if k >= 1)
    if not (lower_bound <= candidate_n <= upper_bound and candidate_n % 2 != 0):
        # Fallback if construction somehow failed to meet criteria
        return get_safe_random_odd(lower_bound, upper_bound)
    
    return candidate_n # Ensure an integer is always returned if previous fallbacks weren't triggered.

# --- Arbitrary Trajectory Forcing (ATF) Heuristic ---

def generate_atf_candidate(lower_bound, upper_bound, trajectory_length, odd_ratio):
    """
    Generates a candidate number using the Arbitrary Trajectory Forcing (ATF) heuristic.
    Forces a random sequence of Odd/Even operations for the first 'trajectory_length' steps.
    """
    # 1. Generate a random valid sequence of Odd (O) and Even (E) operations
    #    enforcing a high O-to-E ratio.
    trajectory = []
    for _ in range(trajectory_length):
        if random.random() < odd_ratio:
            trajectory.append('O')
        else:
            trajectory.append('E')

    # 2. Calculate the exact modulo M = 2^K and the required residue R
    #    that guarantees a number will perfectly follow this sequence for its first K steps.
    M = 1 << trajectory_length # M = 2^K

    # Brute-force search for R from 0 to M-1
    R = -1 # Initialize R to an invalid value
    for candidate_R in range(M):
        temp_n = candidate_R
        follows_trajectory = True
        for i in range(trajectory_length):
            target_parity = 1 if trajectory[i] == 'O' else 0
            current_parity = temp_n % 2

            if current_parity != target_parity:
                follows_trajectory = False
                break
            
            # Simulate one Collatz step to get the next value for parity check
            if temp_n % 2 == 0:
                temp_n //= 2
            else:
                temp_n = (3 * temp_n + 1) // 2
        
        if follows_trajectory:
            R = candidate_R
            break
    
    if R == -1:
        # This should ideally not happen for valid trajectories, but as a safeguard
        # Fallback to a simple random odd number within the range
        return get_safe_random_odd(lower_bound, upper_bound)

        # 3. Generate candidates n = m * M + R within the dynamically provided bounds.
    # We want lower_bound <= m * M + R <= upper_bound
    # (lower_bound - R) / M <= m <= (upper_bound - R) / M

    min_m = (lower_bound - R) // M
    max_m = (upper_bound - R) // M

    # Ensure min_m is at least 0, as m must be non-negative
    min_m = max(0, min_m)

    if min_m > max_m:
        # This can happen if the range is too small or R is too large for the range
        # Fallback to a simple random odd number within the range
        return get_safe_random_odd(lower_bound, upper_bound)

    # Randomly select m
    m = random.randint(min_m, max_m)
    candidate_n = m * M + R
    
    # Ensure the candidate is within bounds and is odd if the first step is 'O'
    # (R construction should handle parity for the first step, but a final check is good)
    if not (lower_bound <= candidate_n <= upper_bound and (candidate_n % 2 != 0 if trajectory[0] == 'O' else True)):
        # Fallback if construction somehow failed to meet criteria
        return get_safe_random_odd(lower_bound, upper_bound)

    return candidate_n

# --- Local Collatz Cloud Perturbation (LCP) Heuristic ---

def generate_lcp_candidate(base_n, lower_bound, upper_bound):
    """
    Generates a candidate number by perturbing a base number using LCP heuristic.
    Applies bit flips, prime add/subtract, or bit shifts.
    Ensures the candidate is odd and within bounds.
    """
    candidate_n = base_n
    
    # Ensure base_n is within bounds and odd, if not, generate a random valid one
    if not (lower_bound <= candidate_n <= upper_bound and candidate_n % 2 != 0):
        candidate_n = get_safe_random_odd(lower_bound, upper_bound)
        if candidate_n < lower_bound: # Ensure it's not below lower_bound after making odd
            candidate_n = lower_bound | 1
        if candidate_n > upper_bound: # Ensure it's not above upper_bound
            candidate_n = upper_bound & ~1 # Make even
            if candidate_n < lower_bound: # If it goes below, just use lower_bound
                candidate_n = lower_bound | 1
            else:
                candidate_n -= 1 # Make odd

    original_n = candidate_n # Keep track of the original for perturbation attempts

    for _ in range(LCP_PERTURBATION_ATTEMPTS):
        perturbed_n = original_n
        perturbation_type = random.random()

        if perturbation_type < LCP_BIT_FLIP_PROBABILITY:
            # Bit flip perturbation
            if perturbed_n > 0:
                num_bits = perturbed_n.bit_length()
                if num_bits > 0:
                    bit_to_flip = random.randint(0, num_bits - 1)
                    perturbed_n ^= (1 << bit_to_flip)
        elif perturbation_type < LCP_BIT_FLIP_PROBABILITY + LCP_PRIME_ADD_SUB_PROBABILITY:
            # Prime add/subtract perturbation
            prime = random.choice(LCP_SMALL_PRIMES)
            if random.random() < 0.5:
                perturbed_n += prime
            else:
                perturbed_n -= prime
        else:
            # Bit shift perturbation
            shift_amount = random.randint(1, 5) # Shift by a small random amount
            if random.random() < 0.5: # Left shift
                perturbed_n <<= shift_amount
            else: # Right shift
                perturbed_n >>= shift_amount
        
        # Ensure perturbed_n is odd and within bounds
        if perturbed_n <= 1: # Collatz sequence is for n > 1
            perturbed_n = original_n # Revert to original if invalid
            continue
        
        if perturbed_n % 2 == 0:
            perturbed_n += 1 # Make it odd

        if not (lower_bound <= perturbed_n <= upper_bound):
            # If out of bounds, try to clamp it or revert
            if perturbed_n < lower_bound:
                perturbed_n = lower_bound | 1 # Ensure odd and at least lower_bound
            elif perturbed_n > upper_bound:
                perturbed_n = upper_bound & ~1 # Make even
                if perturbed_n < lower_bound: # If it goes below, just use lower_bound
                    perturbed_n = lower_bound | 1
                else:
                    perturbed_n -= 1 # Make odd
            
            if not (lower_bound <= perturbed_n <= upper_bound and perturbed_n % 2 != 0):
                perturbed_n = original_n # Revert if clamping failed to produce valid number
                continue
        
        # If a valid perturbed number is found, return it.
        # The search_for_high_gamma will determine if it's "better"
        return perturbed_n
    
    # If after all attempts, no valid perturbed number is found, return the original base_n
    # or a random odd number within bounds as a fallback.
    if not (lower_bound <= original_n <= upper_bound and original_n % 2 != 0):
        return get_safe_random_odd(lower_bound, upper_bound)
    return original_n

# --- Affine Magnitude Bootstrapping (AMB) Heuristic ---

def generate_amb_candidate(base_n, lower_bound, upper_bound):
    """
    Generates a candidate number by applying affine transformations to a base number
    using the AMB heuristic.
    Ensures the candidate is odd and within bounds.
    """
    candidate_n = base_n

    # Ensure base_n is within bounds and odd, if not, generate a random valid one
    if not (lower_bound <= candidate_n <= upper_bound and candidate_n % 2 != 0):
        candidate_n = get_safe_random_odd(lower_bound, upper_bound)
        if candidate_n < lower_bound:
            candidate_n = lower_bound | 1
        if candidate_n > upper_bound:
            candidate_n = upper_bound & ~1
            if candidate_n < lower_bound:
                candidate_n = lower_bound | 1
            else:
                candidate_n -= 1

    original_n = candidate_n # Keep track of the original for perturbation attempts

    for _ in range(AMB_PERTURBATION_ATTEMPTS):
        perturbed_n = original_n
        transformation_type = random.random()

        if transformation_type < 0.5: # 50% chance for multiplicative + offset
            large_prime = random.choice(AMB_LARGE_PRIMES)
            offset = random.randint(AMB_OFFSET_RANGE[0], AMB_OFFSET_RANGE[1])
            perturbed_n = (original_n * large_prime) + offset
        else: # 50% chance for bit shift + tail pattern
            shift_amount = random.randint(AMB_BIT_SHIFT_RANGE[0], AMB_BIT_SHIFT_RANGE[1])
            # Generate a small odd tail pattern
            tail_pattern = random.randrange(1, 100, 2) # Small odd number
            perturbed_n = (original_n << shift_amount) + tail_pattern
        
        # Ensure perturbed_n is odd and within bounds
        if perturbed_n <= 1: # Collatz sequence is for n > 1
            perturbed_n = original_n # Revert to original if invalid
            continue
        
        if perturbed_n % 2 == 0:
            perturbed_n += 1 # Make it odd

        if not (lower_bound <= perturbed_n <= upper_bound):
            # If out of bounds, try to clamp it or revert
            if perturbed_n < lower_bound:
                perturbed_n = lower_bound | 1 # Ensure odd and at least lower_bound
            elif perturbed_n > upper_bound:
                perturbed_n = upper_bound & ~1 # Make even
                if perturbed_n < lower_bound:
                    perturbed_n = lower_bound | 1
                else:
                    perturbed_n -= 1 # Make odd
            
            if not (lower_bound <= perturbed_n <= upper_bound and perturbed_n % 2 != 0):
                perturbed_n = original_n # Revert if clamping failed to produce valid number
                continue
        
        # If a valid perturbed number is found, return it.
        return perturbed_n
    
    # If after all attempts, no valid perturbed number is found, return the original base_n
    # or a random odd number within bounds as a fallback.
    if not (lower_bound <= original_n <= upper_bound and original_n % 2 != 0):
        return get_safe_random_odd(lower_bound, upper_bound)
    return original_n




# --- Main Search Function ---

def search_for_high_gamma(lower_bound, upper_bound, strategy_name, time_limit_seconds):
    """
    Performs a search for high gamma Collatz numbers using a specified strategy.
    Manages time limits and persists the best found candidate.
    """
    start_time = time.perf_counter()
    
    # Load previous best candidate
    current_best = load_state()
    best_n = current_best['n']
    best_gamma = current_best['gamma']
    best_sequence_length = current_best['sequence_length']
    
    print(f"Starting search with initial best: n={best_n}, gamma={best_gamma:.6f} (from {current_best['source_heuristic']})")

    candidates_processed = 0
    while time.perf_counter() - start_time < time_limit_seconds:
        if candidates_processed >= NUM_CANDIDATES_PER_RUN:
            # For this initial run, we only generate a fixed number of candidates
            break

        # Generate a candidate based on the specified strategy
        if strategy_name == "CMS_heuristic_v3":
            candidate_n = generate_cms_candidate(lower_bound, upper_bound, MIN_LSB_ONES, MAX_LSB_ONES)
        elif strategy_name == "ATF_heuristic":
            candidate_n = generate_atf_candidate(lower_bound, upper_bound, ATF_TRAJECTORY_LENGTH, ATF_ODD_RATIO)
        elif strategy_name == "LCP_heuristic":
            # LCP perturbs the current best_n found so far in this run or loaded from state
            candidate_n = generate_lcp_candidate(best_n, lower_bound, upper_bound)
        elif strategy_name == "AMB_heuristic":
            # AMB applies affine transformations to the current best_n
            candidate_n = generate_amb_candidate(best_n, lower_bound, upper_bound)
        elif strategy_name == "EBA_heuristic":
            # EBA uses the current best_n as a starting point for its population
            candidate_n = generate_eba_candidate(lower_bound, upper_bound, time_limit_seconds - (time.perf_counter() - start_time), best_n, best_gamma, best_sequence_length)
        else:
            raise ValueError(f"Unknown search strategy: {strategy_name}")
        
        # Ensure candidate_n is greater than 1
        if candidate_n <= 1:
            continue

        # Calculate sequence length and gamma
        seq_len = collatz_sequence_length(candidate_n)
        gamma = calculate_gamma(candidate_n, seq_len)

        # Update best candidate if current one is better
        if gamma > best_gamma:
            best_gamma = gamma
            best_n = candidate_n
            best_sequence_length = seq_len
            print(f"New best found: n={best_n}, gamma={best_gamma:.6f}, length={best_sequence_length} (strategy: {strategy_name})")
        
        candidates_processed += 1

    print(f"Candidates processed before time limit: {candidates_processed}")

    # Save the best candidate found in this run
    save_state(best_n, best_gamma, best_sequence_length, strategy_name)
    
    end_time = time.perf_counter()
    print(f"Search completed in {end_time - start_time:.2f} seconds.")
    print(f"Final best candidate: n={best_n}, gamma={best_gamma:.6f}, length={best_sequence_length}")

    return best_n, best_gamma, best_sequence_length


# --- Evolutionary Bit-String Algorithm (EBA) Heuristic ---

def generate_eba_candidate(lower_bound, upper_bound, time_limit_seconds, current_best_n, current_best_gamma, current_best_length):
    """
    Generates a candidate number using the Evolutionary Bit-String Algorithm (EBA) heuristic.
    Initializes a population, performs crossover and mutation, and selects based on gamma fitness.
    """
    start_time = time.perf_counter()
    
    # Helper to generate a random odd number within bounds
    def get_random_odd_candidate():
        # Generate a random odd number within the range [lower_bound, upper_bound).
        # get_safe_random_odd handles the randrange ValueError and ensures oddness.
        # However, its fallback might return a number >= upper_bound.
        
        while True:
            num = get_safe_random_odd(lower_bound, upper_bound)
            
            # If the number is within the strict bounds, return it.
            if lower_bound <= num < upper_bound:
                return num
            
            # If num is outside the strict bounds, try to find a valid one.
            # This happens if get_safe_random_odd's fallback returned lower_bound | 1
            # and that value was >= upper_bound.
            
            # Attempt to find an odd number by decrementing from upper_bound - 1
            # until lower_bound is reached.
            temp_candidate = upper_bound - 1
            while temp_candidate >= lower_bound:
                if temp_candidate % 2 != 0:
                    return temp_candidate
                temp_candidate -= 1
            
            # If no odd number found in [lower_bound, upper_bound), this is an extreme edge case.
            # This implies the interval contains no odd numbers.
            # In this scenario, we must return *something* that is odd and >= lower_bound.
            # The most reasonable fallback is lower_bound | 1.
            # This will break the while True loop.
            return lower_bound | 1 # This will break the while True loop.

    # 1. Initialize population
    population = []
    # Add current_best_n to the initial population if it's valid and not 2
    if current_best_n > 1 and lower_bound <= current_best_n <= upper_bound and current_best_n % 2 != 0:
        population.append(current_best_n)
    
    while len(population) < EBA_POPULATION_SIZE:
        population.append(get_random_odd_candidate())

    best_n_in_run = current_best_n
    best_gamma_in_run = current_best_gamma
    best_length_in_run = current_best_length

    generation = 0
    while time.perf_counter() - start_time < time_limit_seconds and generation < EBA_MAX_GENERATIONS_PER_RUN:
        # 2. Fitness Evaluation
        # Store (n, gamma, sequence_length) tuples
        evaluated_population = []
        for n_val in population:
            if n_val <= 1: # Skip invalid numbers
                continue
            seq_len = collatz_sequence_length(n_val)
            gamma = calculate_gamma(n_val, seq_len)
            evaluated_population.append((n_val, gamma, seq_len))
            
            # Update best in run
            if gamma > best_gamma_in_run:
                best_gamma_in_run = gamma
                best_n_in_run = n_val
                best_length_in_run = seq_len

        # Sort by gamma (fitness) in descending order
        evaluated_population.sort(key=lambda x: x[1], reverse=True)

        # 3. Selection: Retain top 50%
        num_to_retain = max(1, int(len(evaluated_population) * EBA_SELECTION_PERCENTAGE))
        parents = [n for n, _, _ in evaluated_population[:num_to_retain]]
        
        if not parents: # Fallback if no valid parents were found
            population = [get_random_odd_candidate() for _ in range(EBA_POPULATION_SIZE)]
            generation += 1
            continue

        # Create next generation
        next_generation = list(parents) # Elitism: carry over best parents

        while len(next_generation) < EBA_POPULATION_SIZE:
            # 4. Crossover
            parent1 = random.choice(parents)
            parent2 = random.choice(parents)

            # Convert to binary strings (remove '0b' prefix)
            bin1 = bin(parent1)[2:]
            bin2 = bin(parent2)[2:]

            # Pad shorter binary string with leading zeros to match length
            max_len = max(len(bin1), len(bin2))
            bin1 = bin1.zfill(max_len)
            bin2 = bin2.zfill(max_len)

            crossover_point = random.randint(1, max_len - 1) # Ensure at least one bit from each parent
            
            # Combine upper bits of parent1 with lower bits of parent2
            offspring_bin = bin1[:crossover_point] + bin2[crossover_point:]
            offspring_n = int(offspring_bin, 2)

            # 5. Mutation
            if random.random() < EBA_MUTATION_RATE:
                num_bits_to_mutate = random.randint(EBA_BITS_TO_MUTATE[0], EBA_BITS_TO_MUTATE[1])
                for _ in range(num_bits_to_mutate):
                    if offspring_n > 0:
                        bit_to_flip = random.randint(0, offspring_n.bit_length() - 1)
                        offspring_n ^= (1 << bit_to_flip)
            
            # Ensure offspring is odd and within bounds
            if offspring_n <= 1:
                offspring_n = get_random_odd_candidate() # Fallback
            elif offspring_n % 2 == 0:
                offspring_n += 1 # Make odd
            
            if not (lower_bound <= offspring_n <= upper_bound):
                offspring_n = get_random_odd_candidate() # Fallback

            next_generation.append(offspring_n)
        
        population = next_generation
        generation += 1
    
    # After generations, ensure the best found candidate is returned
    # If no valid candidate was found during the run, return a random one
    if best_n_in_run <= 1 or not (lower_bound <= best_n_in_run <= upper_bound and best_n_in_run % 2 != 0):
        best_n_in_run = get_random_odd_candidate()
        best_length_in_run = collatz_sequence_length(best_n_in_run)
        best_gamma_in_run = calculate_gamma(best_n_in_run, best_length_in_run)

    return best_n_in_run


if __name__ == "__main__":
    # Project's mandated overall search range
    PROJECT_MIN_N = int(2.36e21)
    PROJECT_MAX_N = 10**300
    GLOBAL_TIME_LIMIT = 58.0 # Project's mandated overall search time constraint is 60s. Allow buffer for file I/O operations and initialization.
    TOTAL_STRATEGIES = 5

    # For initial testing, let's use a single interval covering the entire range
    # In later phases, we might generate multiple sub-intervals
    search_intervals = generate_search_sub_intervals(PROJECT_MIN_N, PROJECT_MAX_N, num_intervals=1)
    
    SEARCH_TIME_LIMIT_PER_STRATEGY = GLOBAL_TIME_LIMIT / (TOTAL_STRATEGIES * len(search_intervals))
    
    overall_best_gamma = 0.0
    overall_best_n = 2
    overall_best_length = 0
    overall_champion_heuristic = "None"

    heuristic_results = {} # Dictionary to store results for each heuristic

    for i, (lower, upper) in enumerate(search_intervals):
        print(f"\n--- Running search for interval {i+1}/{len(search_intervals)}: [{lower}, {upper}] ---")
        
        # Run CMS heuristic
        print(f"\n--- Running CMS_heuristic_v3 for interval {i+1}/{len(search_intervals)}: [{lower}, {upper}] ---")
        n_cms, gamma_cms, length_cms = search_for_high_gamma(
            lower_bound=lower, 
            upper_bound=upper, 
            strategy_name="CMS_heuristic_v3", 
            time_limit_seconds=SEARCH_TIME_LIMIT_PER_STRATEGY
        )
        heuristic_results["CMS_heuristic_v3"] = {"n": n_cms, "gamma": gamma_cms, "length": length_cms}
        if gamma_cms > overall_best_gamma:
            overall_best_gamma = gamma_cms
            overall_best_n = n_cms
            overall_best_length = length_cms
            overall_champion_heuristic = "CMS_heuristic_v3"

        # Run ATF heuristic
        print(f"\n--- Running ATF_heuristic for interval {i+1}/{len(search_intervals)}: [{lower}, {upper}] ---")
        n_atf, gamma_atf, length_atf = search_for_high_gamma(
            lower_bound=lower, 
            upper_bound=upper, 
            strategy_name="ATF_heuristic", 
            time_limit_seconds=SEARCH_TIME_LIMIT_PER_STRATEGY
        )
        heuristic_results["ATF_heuristic"] = {"n": n_atf, "gamma": gamma_atf, "length": length_atf}
        if gamma_atf > overall_best_gamma:
            overall_best_gamma = gamma_atf
            overall_best_n = n_atf
            overall_best_length = length_atf
            overall_champion_heuristic = "ATF_heuristic"

        # Run LCP heuristic
        print(f"\n--- Running LCP_heuristic for interval {i+1}/{len(search_intervals)}: [{lower}, {upper}] ---")
        n_lcp, gamma_lcp, length_lcp = search_for_high_gamma(
            lower_bound=lower, 
            upper_bound=upper, 
            strategy_name="LCP_heuristic", 
            time_limit_seconds=SEARCH_TIME_LIMIT_PER_STRATEGY
        )
        heuristic_results["LCP_heuristic"] = {"n": n_lcp, "gamma": gamma_lcp, "length": length_lcp}
        if gamma_lcp > overall_best_gamma:
            overall_best_gamma = gamma_lcp
            overall_best_n = n_lcp
            overall_best_length = length_lcp
            overall_champion_heuristic = "LCP_heuristic"

        # Run AMB heuristic
        print(f"\n--- Running AMB_heuristic for interval {i+1}/{len(search_intervals)}: [{lower}, {upper}] ---")
        n_amb, gamma_amb, length_amb = search_for_high_gamma(
            lower_bound=lower, 
            upper_bound=upper, 
            strategy_name="AMB_heuristic", 
            time_limit_seconds=SEARCH_TIME_LIMIT_PER_STRATEGY
        )
        heuristic_results["AMB_heuristic"] = {"n": n_amb, "gamma": gamma_amb, "length": length_amb}
        if gamma_amb > overall_best_gamma:
            overall_best_gamma = gamma_amb
            overall_best_n = n_amb
            overall_best_length = length_amb
            overall_champion_heuristic = "AMB_heuristic"

        # Run EBA heuristic
        print(f"\n--- Running EBA_heuristic for interval {i+1}/{len(search_intervals)}: [{lower}, {upper}] ---")
        n_eba, gamma_eba, length_eba = search_for_high_gamma(
            lower_bound=lower, 
            upper_bound=upper, 
            strategy_name="EBA_heuristic", 
            time_limit_seconds=SEARCH_TIME_LIMIT_PER_STRATEGY
        )
        heuristic_results["EBA_heuristic"] = {"n": n_eba, "gamma": gamma_eba, "length": length_eba}
        if gamma_eba > overall_best_gamma:
            overall_best_gamma = gamma_eba
            overall_best_n = n_eba
            overall_best_length = length_eba
            overall_champion_heuristic = "EBA_heuristic"

    print(f"\n--- Overall Best Candidate Found ---")
    print(f"n={overall_best_n}, gamma={overall_best_gamma:.6f}, length={overall_best_length}, champion_heuristic={overall_champion_heuristic}")
    print(f"[OPTIMIZER_METRIC]: {overall_best_gamma}") # Required for Optimizer tool

    print("\n--- Comparative Performance Metrics (All Heuristics) ---")
    for heuristic, results in heuristic_results.items():
        print(f"Heuristic: {heuristic}")
        print(f"  Best N: {results['n']}")
        print(f"  Best Gamma: {results['gamma']:.6f}")
        print(f"  Sequence Length: {results['length']}")
