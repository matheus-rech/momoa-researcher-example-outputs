import unittest
import math
import time
from collections import deque
from decimal import Decimal, getcontext # Added Decimal and getcontext

# Assuming strategies.py is in the parent directory for import
import sys
import os
import itertools # Added for programmatic time mocking
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from unittest.mock import patch
from strategies import mersenne_proth_generator, collatz_sequence_length, calculate_gamma, inverse_collatz_local_optimizer, LOWER_BOUND, UPPER_BOUND

class TestMersenneProthGenerator(unittest.TestCase):

    def test_mersenne_proth_generator_constraints(self):
        # Test with a short time limit to get a sample of numbers from the generator
        test_time_limit = 5 # seconds
        candidates_to_check = []
        
        # Directly use the generator to collect candidates
        for n in mersenne_proth_generator(time_limit=test_time_limit):
            candidates_to_check.append(n)
            if len(candidates_to_check) >= 100: # Limit collected candidates to avoid excessive memory/time in test
                break

        self.assertGreater(len(candidates_to_check), 0, "No candidates were generated for testing.")
        
        for n in candidates_to_check:
            # 1. The number falls within the global bit/magnitude bounds.
            self.assertGreater(n, LOWER_BOUND, f"Generated number {n} is not greater than LOWER_BOUND.")
            self.assertLess(n, UPPER_BOUND, f"Generated number {n} is not less than UPPER_BOUND.")
            
            # 2. The number is strictly = 1 or 5 mod 6.
            self.assertTrue(n % 6 == 1 or n % 6 == 5, 
                            f"Generated number {n} does not satisfy n % 6 == 1 or n % 6 == 5.")
            
            # 3. The number is valid (Mersenne or Proth form).
            # Check if n is a Mersenne number (2^p - 1)
            is_mersenne = False
            if (n + 1) & n == 0 and n > 0: # Check if n+1 is a power of 2
                is_mersenne = True

            # Check if n is a Proth number (k * 2^p + 1 with k odd, k < 2^p)
            is_proth = False
            if n > 1:
                temp_n = n - 1
                if temp_n > 0:
                    p_val = 0
                    while temp_n > 0 and temp_n % 2 == 0:
                        temp_n //= 2
                        p_val += 1
                    k_val = temp_n
                    if k_val % 2 == 1 and k_val < (1 << p_val): # Proth condition: k is odd and k < 2^p
                        is_proth = True
            
            # Check if n is a simple Proth number (2^p + 1) - a special case of Proth where k=1
            is_simple_proth = False
            if n > 1 and (n - 1) & (n - 2) == 0: # Check if n-1 is a power of 2
                is_simple_proth = True

            self.assertTrue(is_mersenne or is_proth or is_simple_proth, 
                            f"Generated number {n} is neither Mersenne nor Proth form.")

    def test_mersenne_proth_randomized_mode(self):
        test_time_limit = 5 # seconds
        sample_size = 100 # Number of candidates to collect for statistical checks
        fixed_seed = 12345 # A fixed seed for replicability

        # --- Test 1: Replicability ---
        # Run the generator once with a fixed seed
        candidates_run1 = []
        for n in mersenne_proth_generator(time_limit=test_time_limit, random_mode=True, seed=fixed_seed):
            candidates_run1.append(n)
            if len(candidates_run1) >= sample_size:
                break
        
        self.assertGreater(len(candidates_run1), 0, "No candidates generated in randomized mode (Run 1).")

        # Run the generator again with the exact same fixed seed
        candidates_run2 = []
        for n in mersenne_proth_generator(time_limit=test_time_limit, random_mode=True, seed=fixed_seed):
            candidates_run2.append(n)
            if len(candidates_run2) >= sample_size:
                break
        
        self.assertEqual(candidates_run1, candidates_run2, "Randomized generator output is not replicable with the same seed.")

        # --- Test 2: Bounds, Residue Heuristic, and Distribution ---
        high_magnitude_threshold = 10**50 # Example threshold for high magnitude
        high_magnitude_count = 0
        
        for n in candidates_run1:
            # 1. The number falls within the global bit/magnitude bounds.
            self.assertGreater(n, LOWER_BOUND, f"Randomized generated number {n} is not greater than LOWER_BOUND.")
            self.assertLess(n, UPPER_BOUND, f"Randomized generated number {n} is not less than UPPER_BOUND.")
            
            # 2. The number adheres to the residue heuristic (n % 6 == 1 or n % 6 == 5).
            # This implicitly covers n % 3 != 0.
            self.assertTrue(n % 6 == 1 or n % 6 == 5, 
                            f"Randomized generated number {n} does not satisfy n % 6 == 1 or n % 6 == 5.")
            
            # 3. Check for high-magnitude distribution
            if n > high_magnitude_threshold:
                high_magnitude_count += 1
        
        # Assert that a significant portion of numbers are high magnitude
        # This confirms "Search Space Diversification"
        # We expect at least 10% of the sample to be above 10^50, given the UPPER_BOUND is 10^300
        expected_min_high_magnitude = max(1, int(sample_size * 0.10)) 
        self.assertGreaterEqual(high_magnitude_count, expected_min_high_magnitude,
                                f"Only {high_magnitude_count} out of {sample_size} randomized numbers exceeded {high_magnitude_threshold}, expected at least {expected_min_high_magnitude} for distribution.")



class TestCalculateGammaPrecision(unittest.TestCase):

    def test_gamma_precision_high_magnitude(self):
        # Define high-magnitude numbers for testing
        # n1: A number where math.log might still be somewhat accurate but decimal shows divergence
        n1 = (10**50) + 7 # A large odd number, but not near 10^300
        # n2: A number near UPPER_BOUND where math.log is expected to fail or lose significant precision
        n2 = (10**299) - 17 # A large odd number near UPPER_BOUND

        # Calculate Collatz sequence lengths
        seq_len1 = collatz_sequence_length(n1)
        seq_len2 = collatz_sequence_length(n2)

        # --- Calculate Gamma using the implemented decimal version ---
        gamma_decimal1 = calculate_gamma(n1, seq_len1)
        gamma_decimal2 = calculate_gamma(n2, seq_len2)

        # --- Calculate Gamma using standard math.log for comparison ---
        # For n1, math.log should still produce a float, but precision differences should be more apparent.
        gamma_math1 = seq_len1 / math.log(n1)
        
        # For n2, math.log is expected to overflow or return inf due to extreme magnitude.
        gamma_math2_overflowed = False
        try:
            gamma_math2 = seq_len2 / math.log(n2)
            if math.isinf(gamma_math2):
                gamma_math2_overflowed = True
        except OverflowError:
            gamma_math2_overflowed = True
        except Exception as e:
            # Catch any other potential errors from math.log with extreme numbers
            gamma_math2_overflowed = True
            print(f"math.log for n2 encountered unexpected error: {e}")


        # Assert that the decimal version provides a different (and implicitly more precise) result
        # for high-magnitude numbers compared to math.log.
        # We expect a difference, not necessarily equality, due to precision.
        
        # Convert math.log result to Decimal for a precise comparison
        gamma_math1_decimal = Decimal(str(gamma_math1))
        self.assertNotEqual(gamma_decimal1, gamma_math1_decimal,
                            msg=f"Decimal gamma for n1 ({n1}) ({gamma_decimal1}) is identical to math.log ({gamma_math1_decimal}). Expected divergence due to precision.")
        
        # For n2, math.log is expected to lose significant precision.
        # We assert that decimal produced a finite number and that its value is not identical to the float result.
        self.assertIsInstance(gamma_decimal2, Decimal, 
                              msg=f"Decimal gamma for n2 ({n2}) is not a Decimal instance.")
        self.assertTrue(gamma_decimal2.is_finite(), 
                        msg=f"Decimal gamma for n2 ({n2}) is not finite, indicating an issue with decimal calculation.")
        
        gamma_math2_decimal = Decimal(str(gamma_math2)) # Convert math.log result to Decimal for comparison
        self.assertNotEqual(gamma_decimal2, gamma_math2_decimal,
                            msg=f"Decimal gamma for n2 ({n2}) ({gamma_decimal2}) is identical to math.log ({gamma_math2_decimal}). Expected divergence due to precision.")


        # Further verification: check consistency of decimal calculation with higher precision
        # This ensures that the decimal module itself is working as expected for precision.
        original_prec = getcontext().prec
        
        # Recalculate with higher precision
        getcontext().prec = 1000 # Double the precision
        gamma_decimal1_higher_prec = calculate_gamma(n1, seq_len1)
        gamma_decimal2_higher_prec = calculate_gamma(n2, seq_len2) # Use original n2 for this check

        # Assert that the results are very close even with higher precision,
        # indicating stability and correctness of the decimal calculation.
        # We use assertAlmostEqual with a high number of places.
        self.assertAlmostEqual(gamma_decimal1, gamma_decimal1_higher_prec, 
                               places=original_prec - 50, # Allow some minor difference due to internal rounding
                               msg="Decimal gamma for n1 changed significantly with higher precision.")
        self.assertAlmostEqual(gamma_decimal2, gamma_decimal2_higher_prec, 
                               places=original_prec - 50, # Allow some minor difference due to internal rounding
                               msg="Decimal gamma for n2 changed significantly with higher precision.")
        
        # Restore original precision
        getcontext().prec = original_prec



class TestInverseCollatzLocalOptimizer(unittest.TestCase):

    def test_inverse_steps_and_bounds(self):
        # Choose a start_n well within the bounds for initial testing
        start_n = 236 * (10**19) + 1000 # Just above LOWER_BOUND
        time_limit = 1 # Short time limit, as we're not testing time here

        # Expected inverse steps for a simple number
        # For start_n = 1000 (if it were allowed, but it's not, so we'll use a valid one)
        # n = 1000 (even) -> n*2 = 2000
        # (2*1000 - 1) // 3 = 1999 // 3 = 666 (not odd, so not valid)

        # Let's pick a start_n that will produce valid inverse steps
        # Example: n = 5 (odd) -> n*2 = 10, (2*5-1)//3 = 3 (odd)
        # We need a large number for start_n
        
        # Let's use a number that is 1 mod 3 and odd, so (2n-1)//3 is an integer and odd
        # Example: n = 236 * (10**19) + 1 (odd, and 1 mod 3)
        # 2n-1 = 2 * (236 * 10**19 + 1) - 1 = 472 * 10**19 + 2 - 1 = 472 * 10**19 + 1
        # (472 * 10**19 + 1) % 3 = (1 * 10**19 + 1) % 3 = (1 + 1) % 3 = 2 % 3 = 2. Not divisible by 3.

        # Let's find a suitable start_n:
        # We need n to be odd.
        # We need (2n-1) to be divisible by 3. This means 2n-1 = 0 mod 3 => 2n = 1 mod 3 => -n = 1 mod 3 => n = -1 mod 3 => n = 2 mod 3.
        # So, n must be odd and n % 3 == 2.
        # Let's pick start_n = LOWER_BOUND + 5.
        # LOWER_BOUND = 236 * (10**19)
        # LOWER_BOUND + 5 = 2360000000000000000005 (odd, and 5 % 3 = 2) - This is a good candidate.
        start_n_valid = LOWER_BOUND + 5 
        
        # Mock time to ensure the loop runs for a few iterations without timing out
        with patch('time.time', side_effect=[0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2]):
            best_n, best_gamma = inverse_collatz_local_optimizer(start_n_valid, time_limit)

            # Verify that the best_n is within bounds
            self.assertGreater(best_n, LOWER_BOUND)
            self.assertLess(best_n, UPPER_BOUND)

            # Verify that inverse steps were generated and explored
            # We can't directly inspect the visited set, but we can infer by checking if
            # the best_n is different from start_n (implying exploration) or if it's one of the direct inverse steps.
            # For start_n_valid = LOWER_BOUND + 5:
            # n_inv1 = (LOWER_BOUND + 5) * 2
            # n_inv2 = (2 * (LOWER_BOUND + 5) - 1) // 3 = (2*LOWER_BOUND + 10 - 1) // 3 = (2*LOWER_BOUND + 9) // 3
            # Since 2*LOWER_BOUND is divisible by 3 (236 * 10^19 is not, but 236 * 10^19 + 9 is)
            # 236 * 10^19 + 5 = 2360000000000000000005
            # (2 * 2360000000000000000005 - 1) // 3 = (4720000000000000000010 - 1) // 3 = 4720000000000000000009 // 3 = 1573333333333333333336.333...
            # This calculation is wrong. Let's re-evaluate (2n-1)//3 for n = 2 mod 3.
            # n = 3k + 2
            # 2n - 1 = 2(3k + 2) - 1 = 6k + 4 - 1 = 6k + 3 = 3(2k + 1)
            # So (2n-1)//3 = 2k + 1. This will always be odd.
            # For start_n_valid = LOWER_BOUND + 5, let's assume LOWER_BOUND is divisible by 3 for simplicity in this comment.
            # If LOWER_BOUND % 3 == 1, then LOWER_BOUND + 5 % 3 == 1+2 = 0 mod 3. This is not 2 mod 3.
            # Let's check LOWER_BOUND % 3: 236 * 10^19 % 3.
            # 2+3+6 = 11 % 3 = 2. So 236 % 3 = 2.
            # 10^19 % 3 = (1)^19 % 3 = 1.
            # So LOWER_BOUND % 3 = (2 * 1) % 3 = 2.
            # Thus, start_n_valid = LOWER_BOUND + 5 = (3k+2) + 5 = 3k+7 = 3(k+2)+1. So start_n_valid % 3 = 1.
            # This means (2 * start_n_valid - 1) is NOT divisible by 3.
            # So, for start_n_valid = LOWER_BOUND + 5, only n*2 will be a valid inverse step.

            # Let's choose a start_n that is odd and n % 3 == 2.
            # LOWER_BOUND = 236 * 10^19. LOWER_BOUND % 3 = 2.
            # So, LOWER_BOUND + 1 is odd and (LOWER_BOUND + 1) % 3 = (2+1)%3 = 0. Not 2.
            # LOWER_BOUND + 2 is even.
            # LOWER_BOUND + 3 is odd and (LOWER_BOUND + 3) % 3 = (2+0)%3 = 2. This is a good candidate!
            start_n_ideal = LOWER_BOUND + 3 # This is odd and (LOWER_BOUND + 3) % 3 == 2

            with patch('time.time', side_effect=[0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2]):
                best_n_ideal, best_gamma_ideal = inverse_collatz_local_optimizer(start_n_ideal, time_limit)

                # Expected inverse steps for start_n_ideal:
                expected_inv1 = start_n_ideal * 2
                expected_inv2 = (2 * start_n_ideal - 1) // 3

                # Check if best_n_ideal is one of the expected values or start_n_ideal itself
                # The function explores, so best_n_ideal could be deeper in the tree.
                # We can assert that the initial candidates are processed and within bounds.
                # The initial gamma for start_n_ideal should be calculated.
                initial_gamma = calculate_gamma(start_n_ideal, collatz_sequence_length(start_n_ideal))
                
                # Since the time limit is short, it might not explore much.
                # We expect best_n_ideal to be at least start_n_ideal or one of its direct inverse steps.
                self.assertIn(best_n_ideal, [start_n_ideal, expected_inv1, expected_inv2],
                              f"Best_n_ideal ({best_n_ideal}) not among initial candidates or direct inverse steps for start_n_ideal ({start_n_ideal}).")
                
                # All generated numbers must be within bounds.
                # This is implicitly tested by the function's internal logic, but we can check the returned best_n.
                self.assertGreater(best_n_ideal, LOWER_BOUND)
                self.assertLess(best_n_ideal, UPPER_BOUND)

    def test_time_limit_handling(self):
        # Test that the function terminates gracefully within the time_limit
        start_n = LOWER_BOUND + 1000 # A valid starting point
        short_time_limit = 0.001 # Very short time limit to force early termination

        # Mock time.time() to simulate time passing
        # The first call is at the start, subsequent calls simulate time passing
        mock_times = [0.0, 0.0005, 0.0009, 0.0011, 0.0013, 0.0014, 0.0015, 0.0016] # Extended to ensure enough mock values for loop iterations and final time capture
        with patch('time.time', side_effect=mock_times) as mock_time:
            start_actual_time = time.time() # This will be 0.0 due to mock
            best_n, best_gamma = inverse_collatz_local_optimizer(start_n, short_time_limit)
            end_actual_time = time.time() # This will be 0.0016 due to mock (mock_times[7])

            # Assert that the function returned before exceeding the time limit significantly
            # The mock ensures it will stop when time.time() > start_time + time_limit
            self.assertLessEqual(end_actual_time - mock_times[0], short_time_limit + 0.001, # Increased buffer to 0.001 for loop iteration and test overhead
                                 "Function did not terminate gracefully within the time limit.")
            
            # Verify that some exploration happened (if possible within the time)
            # If start_n is valid, it should at least calculate its own gamma.
            initial_gamma = calculate_gamma(start_n, collatz_sequence_length(start_n))
            self.assertIsInstance(best_gamma, Decimal)
            self.assertTrue(best_gamma >= initial_gamma or best_n == start_n,
                            "No valid gamma found or initial gamma not calculated before timeout.")

    def test_gamma_value_improvement(self):
        # Create a scenario where a direct inverse step has a better gamma
        # This is hard to guarantee with real Collatz, so we'll mock calculate_gamma
        start_n = LOWER_BOUND + 10000 # A valid number
        time_limit = 1 # Enough time for a few steps

        # Mock calculate_gamma to return specific values
        # We want start_n's gamma to be lower than one of its inverse steps
        mock_gamma_values = {
            start_n: Decimal('10.0'),
            start_n * 2: Decimal('12.0'), # This should be the new best
            (2 * start_n - 1) // 3: Decimal('9.0') # Assuming this is valid and odd
        }

        # Ensure (2 * start_n - 1) // 3 is valid and odd for the mock
        # start_n = LOWER_BOUND + 10000. LOWER_BOUND % 3 = 2. 10000 % 3 = 1.
        # So start_n % 3 = (2+1)%3 = 0. This means (2*start_n - 1) is not divisible by 3.
        # Let's pick a start_n that is odd and n % 3 == 2.
        start_n_for_gamma_test = LOWER_BOUND + 3 # Odd, and %3 == 2
        mock_gamma_values = {
            start_n_for_gamma_test: Decimal('10.0'),
            start_n_for_gamma_test * 2: Decimal('12.0'),
            (2 * start_n_for_gamma_test - 1) // 3: Decimal('11.0')
        }

        with patch('time.time', side_effect=[0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2]), \
             patch('strategies.calculate_gamma', side_effect=lambda n, seq_len: mock_gamma_values.get(n, Decimal('0.0'))):
            
            best_n, best_gamma = inverse_collatz_local_optimizer(start_n_for_gamma_test, time_limit)

            # Assert that the best_n and best_gamma reflect the improved value
            expected_best_n = start_n_for_gamma_test * 2
            expected_best_gamma = Decimal('12.0')

            self.assertEqual(best_n, expected_best_n, "Function did not return the number with the highest mocked gamma.")
            self.assertEqual(best_gamma, expected_best_gamma, "Function did not return the highest mocked gamma value.")

    def test_visited_set_usage(self):
        # This is hard to test directly without exposing internal state.
        # We can infer its usage by ensuring the search doesn't get stuck in a loop
        # or re-process the same number if it's generated multiple times.
        # For a simple test, we can check that the number of candidates processed
        # doesn't explode for a small, bounded search.

        # Choose a start_n that might generate a cycle or re-visit numbers quickly
        # For example, 4 -> 2 -> 1. Inverse: 1 -> 2 -> 4.
        # We need numbers within our LOWER_BOUND.
        # Let's use a number that is part of a small inverse chain.
        # Example: 2 * (LOWER_BOUND + 3) -> (LOWER_BOUND + 3)
        start_n = LOWER_BOUND + 3
        time_limit = 0.1 # Short time limit

        # We'll mock collatz_sequence_length and calculate_gamma to avoid actual computation
        # and focus on the traversal logic.
        with patch('time.time', side_effect=[0.0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.1, 0.11]), \
             patch('strategies.collatz_sequence_length', return_value=100), \
             patch('strategies.calculate_gamma', return_value=Decimal('10.0')):
            
            # The main assertion here is that it completes without infinite looping
            # and that the best_n is within the expected range of explored numbers.
            best_n, best_gamma = inverse_collatz_local_optimizer(start_n, time_limit)
            
            # If the visited set wasn't working, it might try to add start_n*2, then (start_n*2)*2, etc.
            # Or if (2n-1)//3 leads back to a visited number.
            # We can't assert the exact path, but we can assert that it doesn't return an absurdly large number
            # that would imply an uncontrolled loop.
            self.assertLess(best_n, start_n * 100, "Visited set might not be preventing excessive exploration.")
            self.assertGreater(best_n, LOWER_BOUND, "Best_n went below lower bound unexpectedly.")

    def test_edge_cases_start_n_out_of_bounds(self):
        # Test with start_n below LOWER_BOUND
        start_n_low = LOWER_BOUND - 100
        best_n_low, best_gamma_low = inverse_collatz_local_optimizer(start_n_low, 1)
        self.assertEqual(best_n_low, start_n_low, "Should return original start_n if out of bounds initially.")
        self.assertEqual(best_gamma_low, Decimal(0), "Gamma should be 0 if start_n is out of bounds.")

        # Test with start_n above UPPER_BOUND
        start_n_high = UPPER_BOUND + 100
        best_n_high, best_gamma_high = inverse_collatz_local_optimizer(start_n_high, 1)
        self.assertEqual(best_n_high, start_n_high, "Should return original start_n if out of bounds initially.")
        self.assertEqual(best_gamma_high, Decimal(0), "Gamma should be 0 if start_n is out of bounds.")

    def test_edge_cases_no_valid_inverse_steps(self):
        # Choose a start_n where (2n-1)//3 is not valid (not divisible by 3 or not odd)
        # And n*2 is the only path.
        # Example: n = 4 (even) - not allowed as start_n must be odd.
        # Let's pick an odd n where (2n-1) is not divisible by 3.
        # n % 3 == 0 or n % 3 == 1.
        # Let start_n = LOWER_BOUND + 1 (odd, and (LOWER_BOUND+1)%3 = 0)
        start_n_no_inv2 = LOWER_BOUND + 1
        time_limit = 0.1

        with patch('time.time', side_effect=[0.0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.1, 0.11]), \
             patch('strategies.collatz_sequence_length', return_value=100), \
             patch('strategies.calculate_gamma', side_effect=lambda n, seq_len: Decimal('10.0') if n == start_n_no_inv2 else Decimal('11.0')):
            
            best_n, best_gamma = inverse_collatz_local_optimizer(start_n_no_inv2, time_limit)
            
            # We expect it to explore n*2 and find a better gamma there.
            self.assertEqual(best_n, start_n_no_inv2 * 2)
            self.assertEqual(best_gamma, Decimal('11.0'))

    def test_start_n_is_best_n(self):
        # Test a scenario where the start_n itself has the highest gamma
        start_n = LOWER_BOUND + 7 # Odd, and (LOWER_BOUND+7)%3 = (2+1)%3 = 0. So only n*2.
        time_limit = 0.1

        with patch('time.time', side_effect=[0.0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.1, 0.11]), \
             patch('strategies.collatz_sequence_length', return_value=100), \
             patch('strategies.calculate_gamma', side_effect=lambda n, seq_len: Decimal('15.0') if n == start_n else Decimal('10.0')):
            
            best_n, best_gamma = inverse_collatz_local_optimizer(start_n, time_limit)
            
            self.assertEqual(best_n, start_n, "Should return start_n if it has the highest gamma.")
            self.assertEqual(best_gamma, Decimal('15.0'), "Should return start_n's gamma if it's the highest.")



class TestHybridCollatzStrategy(unittest.TestCase):

    def setUp(self):
        # Common setup for mocks
        self.mock_teleport_gen_patcher = patch('strategies.mersenne_proth_generator')
        self.mock_teleport_gen = self.mock_teleport_gen_patcher.start()

        self.mock_local_optimizer_patcher = patch('strategies.inverse_collatz_local_optimizer')
        self.mock_local_optimizer = self.mock_local_optimizer_patcher.start()

        self.mock_time_patcher = patch('time.time')
        self.mock_time = self.mock_time_patcher.start()
        self.mock_time.side_effect = itertools.count(start=0.0, step=0.01)

        # Mock logging to prevent excessive output during tests
        self.mock_logging_patcher = patch('strategies.logging')
        self.mock_logging = self.mock_logging_patcher.start()
        self.mock_logging.info.return_value = None # Suppress info logs

    def tearDown(self):
        self.mock_teleport_gen_patcher.stop()
        self.mock_local_optimizer_patcher.stop()
        self.mock_time_patcher.stop()
        self.mock_logging_patcher.stop()

    def test_time_limit_adherence(self):
        from strategies import hybrid_collatz_strategy
        test_time_limit = 1.0 # seconds

        # Configure mocks for a few iterations
        self.mock_teleport_gen.return_value = iter([LOWER_BOUND + 100, LOWER_BOUND + 200, LOWER_BOUND + 300])
        self.mock_local_optimizer.side_effect = [
            (LOWER_BOUND + 101, Decimal('10.5')),
            (LOWER_BOUND + 201, Decimal('11.0')),
            (LOWER_BOUND + 301, Decimal('11.5'))
        ]

        # Reset mocks for this specific test to ensure clean state for time.time()
        self.mock_teleport_gen.reset_mock()
        self.mock_local_optimizer.reset_mock()
        self.mock_time.reset_mock(side_effect=True) # Reset side_effect as well
        self.mock_time.side_effect = itertools.count(start=0.0, step=0.01) # Re-initialize time mock

        best_n, best_gamma = hybrid_collatz_strategy(time_limit=test_time_limit)

        # Assert that the number of calls to sub-functions is limited by the time.
        # With the internal MIN_ITERATION_TIME_SLICE of 0.1, and time_limit of 1.0,
        # the loop should run until time_elapsed > 0.9.
        # Each iteration consumes some time, so we expect a few iterations.
        # The exact number of calls depends on the internal time budgeting, but it should be finite.
        self.assertGreater(self.mock_teleport_gen.call_count, 0, "Teleportation generator was not called.")
        self.assertGreater(self.mock_local_optimizer.call_count, 0, "Local optimizer was not called.")
        
        # The final best_gamma should be from the last successful iteration if it improved.
        # In this mock setup, the last iteration provides the best gamma.
        self.assertEqual(best_gamma, Decimal('11.5'))
        self.assertEqual(best_n, LOWER_BOUND + 301)

        # Verify that the total time elapsed is within a reasonable margin of the time_limit.
        # The last time value returned by the mock should be close to the time_limit.
        # We can check that the last time value requested by the system is <= time_limit + a small buffer.
        # Since itertools.count is used, the mock_time.call_args_list will contain the calls.
        last_time_call = self.mock_time.call_args_list[-1].args[0] if self.mock_time.call_args_list else 0.0
        self.assertLessEqual(last_time_call, test_time_limit + 0.1, "Strategy exceeded time limit significantly.")

        # Teleportation yields a candidate
        self.mock_teleport_gen.return_value = iter([LOWER_BOUND + 100, LOWER_BOUND + 200, LOWER_BOUND + 300])
        # Local optimizer returns a result
        self.mock_local_optimizer.side_effect = [
            (LOWER_BOUND + 101, Decimal('10.5')),
            (LOWER_BOUND + 201, Decimal('11.0')),
            (LOWER_BOUND + 301, Decimal('11.5'))
        ]

        best_n, best_gamma = hybrid_collatz_strategy(time_limit=test_time_limit)

        # Assert that the strategy stopped around the time limit.
        # The loop should run as long as time_remaining >= MIN_ITERATION_TIME_SLICE (0.1s).
        # The time.time() values are 0.0, 0.1, 0.2, ..., 0.8, 0.85, 0.90, 0.95, 1.00, 1.05, 1.10
        # Iteration 1: time_elapsed=0.0, time_remaining=1.0. Calls teleport_gen (budget 0.25), local_opt (budget 0.75).
        # Let's assume each sub-call advances time by its budget.
        # This is getting complicated due to the internal time budgeting.
        # A simpler test for time adherence is to ensure that the number of iterations is finite
        # and that the function returns within a reasonable margin of the mocked time limit.
        
        # Let's simplify the mock_time.side_effect to just ensure it progresses and eventually exceeds the limit.
        # The key is that the function *does not hang* and *returns a result*.
        # The mock_time.side_effect should be long enough for a few iterations, then exceed the limit.
        # The `_check_overall_timeout` function is the critical part.
        
        # Let's assume each iteration of the while loop in hybrid_collatz_strategy takes a fixed amount of time
        # for the purpose of this mock, or that the mock_time.side_effect values are the *actual* time.time() values.
        # The `_check_overall_timeout` function is called at the start of the loop.
        # `time_elapsed = time.time() - overall_start_time`
        # `time_remaining = time_limit - time_elapsed`
        # Loop breaks if `time_remaining < MIN_ITERATION_TIME_SLICE` (0.1s).
        # So, if `time_limit = 1.0`, loop breaks when `time_elapsed > 0.9`.
        
        # Let's set mock_time to simulate this:
        self.mock_time.side_effect = [0.0, # overall_start_time
                                      0.05, # after first _check_overall_timeout, before teleportation
                                      0.15, # after teleportation
                                      0.25, # after local_opt
                                      0.30, # start of next iteration
                                      0.35, # after first _check_overall_timeout
                                      0.45, # after teleportation
                                      0.55, # after local_opt
                                      0.60, # start of next iteration
                                      0.65, # after first _check_overall_timeout
                                      0.75, # after teleportation
                                      0.85, # after local_opt
                                      0.90, # start of next iteration (time_elapsed = 0.90, time_remaining = 0.10)
                                      0.95, # after first _check_overall_timeout (time_elapsed = 0.95, time_remaining = 0.05) -> should break here
                                      1.00, 1.05, 1.10 # extra values
                                     ]
        
        # Reset mocks again for this refined time test
        self.mock_teleport_gen.reset_mock()
        self.mock_local_optimizer.reset_mock()

        # Teleportation yields a candidate
        self.mock_teleport_gen.return_value = iter([LOWER_BOUND + 100, LOWER_BOUND + 200, LOWER_BOUND + 300])
        # Local optimizer returns a result
        self.mock_local_optimizer.side_effect = [
            (LOWER_BOUND + 101, Decimal('10.5')),
            (LOWER_BOUND + 201, Decimal('11.0')),
            (LOWER_BOUND + 301, Decimal('11.5'))
        ]

        best_n, best_gamma = hybrid_collatz_strategy(time_limit=test_time_limit)

        # Assert that the number of calls to sub-functions is limited by the time.
        # With the mock_time.side_effect, it should run 3 full iterations and then break.
        # Each iteration calls teleport_gen once and local_optimizer once.
        self.assertEqual(self.mock_teleport_gen.call_count, 3, "Teleportation generator not called expected number of times.")
        self.assertEqual(self.mock_local_optimizer.call_count, 3, "Local optimizer not called expected number of times.")
        
        # The final best_gamma should be from the last successful iteration
        self.assertEqual(best_gamma, Decimal('11.5'))
        self.assertEqual(best_n, LOWER_BOUND + 301)

        # Ensure the last time.time() call was within a reasonable bound of the time_limit
        # The last value in side_effect that was used should be around 0.95.
        # The function should return before the mock_time.side_effect reaches 1.0.
        # This is implicitly tested by the call counts.

if __name__ == '__main__':
    unittest.main()