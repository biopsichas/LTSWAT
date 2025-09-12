import main_measures_test
measures_to_test_all = ["0", "1.4.1.1.", "1.4.1.2", "1.4.1.3a", "1.4.1.3b", "1.4.1.4", "1.4.1.5", "1.4.1.6", "1.4.1.7", "1.4.1.8a", "1.4.1.8b", "1.4.1.9", "1.4.1.10", "1.4.1.11"]
for measures_to_test in measures_to_test_all:
    main_measures_test.test_my_measure([measures_to_test])
