import unittest
import time
from unittest.mock import MagicMock, patch
import sys
import os

# Add the parent directory to the sys.path to allow importing from search_manager and strategies
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from decimal import Decimal # Added for Decimal type in tests
from search_manager import run_all_strategies, verify_gamma, _independent_collatz_sequence_length # Updated import after removing calculate_odd_fraction
from strategies import collatz_sequence_length, calculate_gamma, LOWER_BOUND, UPPER_BOUND

class TestSearchManager(unittest.TestCase):

    def setUp(self):
        # Reset global best_n and best_gamma for each test if they were part of SearchManager class
        # Since run_all_strategies is a function, its internal state is fresh per call.
        pass

    @patch('search_manager.collatz_sequence_length', side_effect=collatz_sequence_length)
    @patch('search_manager.calculate_gamma', side_effect=calculate_gamma)
    def test_run_all_strategies_generator_handling(self, mock_calculate_gamma, mock_collatz_sequence_length):
        print("\n--- Running test_run_all_strategies_generator_handling ---")
        
        # Mock a generator strategy
        def mock_generator_strategy(time_limit):
            yield 10 # Should be skipped (<=1)
            yield 7 # gamma = collatz_sequence_length(7)/log(7) = 16/1.94 = 8.24
            yield 27 # gamma = collatz_sequence_length(27)/log(27) = 111/3.29 = 33.73 (best)
            yield 3 # gamma = collatz_sequence_length(3)/log(3) = 7/1.09 = 6.42
            yield 1 # Should be skipped (<=1)
            yield 100 # gamma = collatz_sequence_length(100)/log(100) = 25/4.60 = 5.43

        mock_strategies = {
            "Test Generator Strategy": mock_generator_strategy
        }

        # Temporarily replace the strategies in search_manager for this test
        results = run_all_strategies(time_limit=10, strategies_to_run=mock_strategies) # Ample time limit for these few candidates

        self.assertIn("Test Generator Strategy", results)
        strategy_results = results["Test Generator Strategy"]

        # Expected best_n is 27, with its corresponding gamma
        expected_best_n = 27
        expected_seq_len = collatz_sequence_length(expected_best_n)
        expected_gamma = calculate_gamma(expected_best_n, expected_seq_len)

        self.assertEqual(strategy_results["best_n"], expected_best_n)
        self.assertAlmostEqual(strategy_results["best_gamma"], expected_gamma, places=2)
        self.assertEqual(strategy_results["sequence_length"], expected_seq_len)
        self.assertGreater(strategy_results["duration_seconds"], 0)
        print(f"  Test Generator Strategy Results: {strategy_results}")
        print("--- Finished test_run_all_strategies_generator_handling ---")

    @patch('search_manager.collatz_sequence_length', side_effect=collatz_sequence_length)
    @patch('search_manager.calculate_gamma', side_effect=calculate_gamma)
    def test_run_all_strategies_tuple_handling(self, mock_calculate_gamma, mock_collatz_sequence_length):
        print("\n--- Running test_run_all_strategies_tuple_handling ---")
        
        # Mock a tuple-returning strategy
        def mock_tuple_strategy(time_limit):
            return 1000, 15.5 # Example best_n, best_gamma

        mock_strategies = {
            "Test Tuple Strategy": mock_tuple_strategy
        }

        results = run_all_strategies(time_limit=10, strategies_to_run=mock_strategies)
        self.assertIn("Test Tuple Strategy", results)
        strategy_results = results["Test Tuple Strategy"]

        self.assertEqual(strategy_results["best_n"], 1000)
        self.assertAlmostEqual(strategy_results["best_gamma"], 15.5, places=2)
        # Sequence length and odd fraction will be calculated based on 1000
        self.assertEqual(strategy_results["sequence_length"], collatz_sequence_length(1000))
        self.assertGreater(strategy_results["duration_seconds"], 0)
        print(f"  Test Tuple Strategy Results: {strategy_results}")
        print("--- Finished test_run_all_strategies_tuple_handling ---")

    @patch('search_manager.collatz_sequence_length', side_effect=collatz_sequence_length)
    @patch('search_manager.calculate_gamma', side_effect=calculate_gamma)
    def test_run_all_strategies_time_limit_enforcement(self, mock_calculate_gamma, mock_collatz_sequence_length):
        print("\n--- Running test_run_all_strategies_time_limit_enforcement ---")
        
        # Mock a generator that yields slowly
        def slow_generator_strategy(time_limit):
            start_time = time.time()
            i = 0
            while True:
                if time.time() - start_time > time_limit:
                    break
                yield 2**i + 1 # Yield some numbers
                i += 1
                time.sleep(0.1) # Simulate work

        mock_strategies = {
            "Slow Generator Strategy": slow_generator_strategy
        }

        # Set a very short time limit
        results = run_all_strategies(time_limit=0.5, strategies_to_run=mock_strategies) 
        self.assertIn("Slow Generator Strategy", results)
        strategy_results = results["Slow Generator Strategy"]

        # The duration should be close to the time_limit
        self.assertAlmostEqual(strategy_results["duration_seconds"], 0.5, delta=0.2)
        # We should have found some best_n before stopping
        self.assertGreater(strategy_results["best_n"], 0)
        print(f"  Slow Generator Strategy Results: {strategy_results}")
        print("--- Finished test_run_all_strategies_time_limit_enforcement ---")

    @patch('search_manager.collatz_sequence_length', side_effect=collatz_sequence_length)
    @patch('search_manager.calculate_gamma', side_effect=calculate_gamma)
    def test_run_all_strategies_error_handling(self, mock_calculate_gamma, mock_collatz_sequence_length):
        print("\n--- Running test_run_all_strategies_error_handling ---")
        
        # Mock a strategy that raises an exception
        def error_strategy(time_limit):
            raise ValueError("Simulated strategy error")

        mock_strategies = {
            "Error Strategy": error_strategy
        }

        # Expect no crash, but an empty result for the errored strategy
        results = run_all_strategies(time_limit=10, strategies_to_run=mock_strategies)

        self.assertIn("Error Strategy", results)
        strategy_results = results["Error Strategy"]

        self.assertEqual(strategy_results["best_n"], 0)
        self.assertEqual(strategy_results["best_gamma"], 0.0)
        self.assertGreater(strategy_results["duration_seconds"], 0)
        print(f"  Error Strategy Results: {strategy_results}")
        print("--- Finished test_run_all_strategies_error_handling ---")

    @patch('search_manager.collatz_sequence_length', side_effect=collatz_sequence_length)
    @patch('search_manager.calculate_gamma', side_effect=calculate_gamma)
    @patch('search_manager.hybrid_collatz_strategy') # Mock the actual strategy to control its output
    def test_run_all_strategies_hybrid_strategy_integration(self, mock_hybrid_strategy, mock_calculate_gamma, mock_collatz_sequence_length):
        print("\n--- Running test_run_all_strategies_hybrid_strategy_integration ---")

        # Define a mock return for the hybrid strategy
        mock_best_n = 123456789012345678901234567890 # A large number
        # Calculate the expected gamma for mock_best_n using the independent verification logic
        expected_seq_len_for_mock_n = _independent_collatz_sequence_length(mock_best_n)
        mock_best_gamma = Decimal(expected_seq_len_for_mock_n) / Decimal(mock_best_n).ln() # Ensure this matches verify_gamma's calculation
        mock_hybrid_strategy.return_value = (mock_best_n, mock_best_gamma)

        # Run only the hybrid strategy, using the mock
        mock_strategies_dict = {
            "Hybrid Collatz Strategy": mock_hybrid_strategy
        }
        results = run_all_strategies(time_limit=10, strategies_to_run=mock_strategies_dict)

        self.assertIn("Hybrid Collatz Strategy", results)
        strategy_results = results["Hybrid Collatz Strategy"]

        self.assertEqual(strategy_results["best_n"], mock_best_n)
        self.assertEqual(strategy_results["best_gamma"], mock_best_gamma)
        self.assertTrue(strategy_results["is_gamma_verified"])
        self.assertAlmostEqual(strategy_results["verified_gamma_value"], mock_best_gamma, places=Decimal('1e-400')) # Compare Decimals with tolerance
        self.assertIn("verified successfully", strategy_results["verification_message"])
        self.assertGreater(strategy_results["duration_seconds"], 0)
        print(f"  Hybrid Collatz Strategy Results: {strategy_results}")
        print("--- Finished test_run_all_strategies_hybrid_strategy_integration ---")

    def test_verify_gamma_discrepancy_flagging(self):
        print("\n--- Running test_verify_gamma_discrepancy_flagging ---")

        # Test case 1: No discrepancy (should pass)
        n_val = 7
        # Recalculate expected gamma using the independent function for ground truth
        expected_seq_len = _independent_collatz_sequence_length(n_val)
        n_decimal = Decimal(n_val)
        expected_gamma = Decimal(expected_seq_len) / n_decimal.ln()

        is_verified, recalculated_gamma, message = verify_gamma(n_val, expected_gamma)
        self.assertTrue(is_verified)
        self.assertAlmostEqual(recalculated_gamma, expected_gamma, places=Decimal('1e-400'))
        self.assertIn("verified successfully", message)
        print(f"  No discrepancy test (N={n_val}): Verified={is_verified}, Recalculated={recalculated_gamma:.10f}, Message='{message}'")

        # Test case 2: Discrepancy (reported gamma is slightly off)
        reported_gamma_off = expected_gamma + Decimal('1e-300') # Introduce a small, detectable error
        is_verified, recalculated_gamma, message = verify_gamma(n_val, reported_gamma_off)
        self.assertFalse(is_verified)
        self.assertAlmostEqual(recalculated_gamma, expected_gamma, places=Decimal('1e-400'))
        self.assertIn("discrepancy detected", message)
        print(f"  Discrepancy test (N={n_val}, reported_gamma_off): Verified={is_verified}, Recalculated={recalculated_gamma:.10f}, Message='{message}'")

        # Test case 3: Discrepancy (reported gamma is significantly different)
        reported_gamma_very_off = Decimal('10.0')
        is_verified, recalculated_gamma, message = verify_gamma(n_val, reported_gamma_very_off)
        self.assertFalse(is_verified)
        self.assertAlmostEqual(recalculated_gamma, expected_gamma, places=Decimal('1e-400'))
        self.assertIn("discrepancy detected", message)
        print(f"  Discrepancy test (N={n_val}, reported_gamma_very_off): Verified={is_verified}, Recalculated={recalculated_gamma:.10f}, Message='{message}'")

        # Test case 4: N <= 1 (edge case)
        is_verified, recalculated_gamma, message = verify_gamma(1, Decimal(0))
        self.assertTrue(is_verified)
        self.assertEqual(recalculated_gamma, Decimal(0))
        self.assertIn("N <= 1", message)
        print(f"  Edge case N=1: Verified={is_verified}, Recalculated={recalculated_gamma}, Message='{message}'")

        is_verified, recalculated_gamma, message = verify_gamma(1, Decimal(10)) # Incorrect reported gamma for N=1
        self.assertFalse(is_verified)
        self.assertEqual(recalculated_gamma, Decimal(0))
        self.assertIn("N <= 1", message)
        self.assertIn("reported gamma 10 != recalculated gamma 0", message)
        print(f"  Edge case N=1 (discrepancy): Verified={is_verified}, Recalculated={recalculated_gamma}, Message='{message}'")

        print("--- Finished test_verify_gamma_discrepancy_flagging ---")

if __name__ == '__main__':
    unittest.main()