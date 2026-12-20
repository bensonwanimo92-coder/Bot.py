"""Small, hand-reviewed Python fundamentals curriculum for the first training run.

This is starter material, not a claim of broad coding competence. The held-out
examples are separated by concept so validation is not a random token slice.
"""
import json
from pathlib import Path

EXAMPLES = [
("variables", "Explain a Python variable and show an example.", "A variable is a name bound to a value. Example: age = 20. The name age refers to the integer 20."),
("types", "What is the difference between int, float, str, and bool?", "int stores whole numbers such as 4; float stores decimal numbers such as 4.5; str stores text such as 'hello'; bool stores True or False."),
("strings", "Write Python code that joins first and last names with a space.", "def full_name(first, last):\n    return first + ' ' + last"),
("fstrings", "Show how to put a name inside a greeting using an f-string.", "def greet(name):\n    return f'Hello, {name}!'"),
("integers", "Write a function that returns the sum of two numbers.", "def add(a, b):\n    return a + b"),
("conditions", "Write a function that returns 'adult' when age is at least 18, otherwise 'minor'.", "def age_group(age):\n    if age >= 18:\n        return 'adult'\n    return 'minor'"),
("comparison", "What does == mean in Python, and how is it different from =?", "The operator == compares two values for equality. A single = assigns a value to a variable."),
("loops", "Write a for loop that prints every item in a list named items.", "for item in items:\n    print(item)"),
("while", "Write a while loop that counts from 1 through 3.", "count = 1\nwhile count <= 3:\n    print(count)\n    count += 1"),
("lists", "Write a function that returns the first item in a list, or None for an empty list.", "def first_item(items):\n    if not items:\n        return None\n    return items[0]"),
("dictionaries", "Create a dictionary for a user with name Ada and age 30.", "user = {'name': 'Ada', 'age': 30}"),
("functions", "Why should a function use return instead of only print when another part of a program needs its result?", "return sends a value back to the caller so other code can store it, compare it, or use it. print only displays text."),
("parameters", "Write a function with a default parameter named greeting set to 'Hello'.", "def greet(name, greeting='Hello'):\n    return f'{greeting}, {name}!'"),
("scope", "What is a local variable?", "A local variable is created inside a function and is normally available only within that function's scope."),
("exceptions", "Handle a ValueError when converting text to an integer and return None on failure.", "def parse_int(text):\n    try:\n        return int(text)\n    except ValueError:\n        return None"),
("debugging", "A function uses total = total + value before total has been assigned. Explain the bug and fix it.", "The variable total is read before it has a value. Initialize it first: total = 0, then add each value."),
("testing", "Write a simple assertion that checks add(2, 3) returns 5.", "assert add(2, 3) == 5"),
("classes", "Define a class Dog whose constructor stores a name.", "class Dog:\n    def __init__(self, name):\n        self.name = name"),
("methods", "Add a method speak to a Dog class that returns 'Woof!'.", "class Dog:\n    def speak(self):\n        return 'Woof!'"),
("recursion", "What two parts should a recursive function have?", "A recursive function needs a base case that stops recursion and a recursive case that moves toward the base case."),
("complexity", "What is the time complexity of scanning every item in a list once?", "The time complexity is O(n), because the number of operations grows linearly with the number of list items."),
("algorithm", "Describe a reliable way to find the largest number in a non-empty list.", "Set largest to the first item. Visit each remaining item and update largest whenever the current item is greater. Return largest."),
("review", "Review this code: def divide(a, b): return a / b. What important edge case should be handled?", "The function should handle b == 0, because division by zero raises ZeroDivisionError. Decide whether to raise a clear error or return a documented alternative."),
("reasoning", "A list has 5, 2, 9, 1. Explain the steps to find its maximum without sorting.", "Start with 5 as the current maximum. Compare 2 and keep 5. Compare 9 and update the maximum to 9. Compare 1 and keep 9. The maximum is 9."),
("response_check", "How should a coding assistant check a proposed solution before presenting it?", "Check that the solution addresses the requirements, inspect boundary cases, reason about complexity, and run appropriate tests in an isolated environment when available. State assumptions and uncertainty."),

("tuples", "When should a tuple be used instead of a list?", "Use a tuple for a fixed collection of values that should not be changed. Use a list when items need to be added, removed, or replaced."),
("sets", "Write code that removes duplicate values from a list while keeping only unique values.", "unique_values = set(values)"),
("slicing", "What does values[1:4] return for a list?", "It returns a new list containing indexes 1, 2, and 3. The stop index 4 is excluded."),
("enumerate", "Write a loop that prints each item with its zero-based index.", "for index, item in enumerate(items):\n    print(index, item)"),
("zip", "How can two lists be traversed pairwise?", "for name, score in zip(names, scores):\n    print(name, score)"),
("comprehension", "Create a list containing the squares of numbers from 0 through 4.", "squares = [number * number for number in range(5)]"),
("sorting", "Sort a list of numbers in ascending order without changing the original list.", "sorted_numbers = sorted(numbers)"),
("searching", "Write a function that returns the index of a target in a list, or -1 if it is absent.", "def find_index(items, target):\n    for index, item in enumerate(items):\n        if item == target:\n            return index\n    return -1"),
("binary_search", "What condition must be true before using binary search on a list?", "The list must already be sorted according to the ordering used by the search."),
("modules", "How do you import the sqrt function from Python's math module?", "from math import sqrt"),
("json", "Show how to convert a Python dictionary to a JSON string.", "import json\nrecord = {'name': 'Ada'}\ntext = json.dumps(record)"),
("files", "Show a safe pattern for reading a UTF-8 text file.", "from pathlib import Path\ntext = Path('notes.txt').read_text(encoding='utf-8')"),
("pathlib", "Create a path to a file named data.txt inside a folder named input.", "from pathlib import Path\nfile_path = Path('input') / 'data.txt'"),
("testing_edges", "What edge cases should be tested for a function that returns the first list item?", "Test an empty list, a one-item list, and a list with several items. Confirm the empty-list behavior is documented."),
("mutability", "Explain why changing a list passed into a function can affect the caller.", "Lists are mutable objects. The function receives a reference to the same list object, so in-place changes are visible to the caller."),
("copying", "How do you make a shallow copy of a list named items?", "copied_items = items.copy()"),
("validation", "Write a function that rejects a negative age with ValueError.", "def validate_age(age):\n    if age < 0:\n        raise ValueError('age cannot be negative')\n    return age"),
("api_design", "Why should a function have a clear return contract?", "A clear return contract tells callers what value or error to expect, makes the function easier to test, and reduces ambiguity."),
("security_input", "Why should user input be validated before it is used in a program?", "Validation checks that input has the expected type, format, and range. It prevents invalid data from causing errors or unsafe behavior."),
("complexity_space", "What is space complexity?", "Space complexity describes how memory use grows as the input size grows."),
("recursion_base", "Write a recursive factorial function with a base case for zero.", "def factorial(n):\n    if n < 0:\n        raise ValueError('n must be non-negative')\n    if n == 0:\n        return 1\n    return n * factorial(n - 1)"),
("binary_search_steps", "Describe the main steps of binary search.", "Check the middle item. If it matches, return its index. If the target is smaller, continue in the left half; otherwise continue in the right half. Stop when no range remains."),
("debugging_traceback", "What information does a Python traceback provide?", "A traceback shows the call sequence leading to an exception, including file names, line numbers, and the exception type and message."),
("review_mutation", "Review this function: def add_item(items, item): items.append(item). What side effect should be documented?", "The function mutates the caller's list in place. Document that behavior or return a new list if mutation is not intended."),
]

# Hold out whole concepts rather than randomly splitting near-duplicate tokens.
VALIDATION_TOPICS = {"recursion", "complexity", "algorithm", "review", "reasoning", "response_check", "binary_search", "complexity_space", "recursion_base", "binary_search_steps", "review_mutation"}

def build(output_dir: str) -> tuple[Path, Path]:
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    train_path, val_path = root / "python_basics_train.jsonl", root / "python_basics_validation.jsonl"
    with train_path.open("w", encoding="utf-8") as train, val_path.open("w", encoding="utf-8") as val:
        for topic, prompt, answer in EXAMPLES:
            record = {"text": f"### Topic: {topic}\nQuestion: {prompt}\nAnswer: {answer}\n"}
            target = val if topic in VALIDATION_TOPICS else train
            target.write(json.dumps(record, ensure_ascii=False) + "\n")
    return train_path, val_path

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="data/seed_curriculum")
    args = parser.parse_args()
    train_file, validation_file = build(args.output)
    print(f"Training examples: {sum(1 for _ in train_file.open(encoding='utf-8'))}")
    print(f"Validation examples: {sum(1 for _ in validation_file.open(encoding='utf-8'))}")
    print(f"Training data: {train_file}")
    print(f"Validation data: {validation_file}")
