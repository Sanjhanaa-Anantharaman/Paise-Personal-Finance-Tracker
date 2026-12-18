CATEGORY_RULES = {
    "Food": ["swiggy", "zomato", "restaurant"],
    "Shopping": ["amazon", "flipkart", "myntra"],
    "Transport": ["uber", "ola", "rapido"],
    "Entertainment": ["netflix", "spotify"],
    "Income": ["salary", "payroll"],
}


def categorize_by_rules(narration: str) -> str:
    normalized_narration = narration.lower()
    for category, keywords in CATEGORY_RULES.items():
        for keyword in keywords:
            if keyword in normalized_narration:
                return category
    return "Uncategorized"
