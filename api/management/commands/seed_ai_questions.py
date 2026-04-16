from django.core.management.base import BaseCommand
from api.aichat.model import AiQuestion


class Command(BaseCommand):
    help = 'Seed AI questions with proper templates'

    def handle(self, *args, **options):
        questions = [
            # Spending Summary Questions
            {
                'question': 'Give me a summary of my expenses',
                'category': 'SPENDING',
                'response_template': 'You have spent ₹{total} in the last {period_days} days across {transaction_count} transactions. Your daily average is ₹{daily_avg}. Top spending category: {top_category} (₹{top_amount}). {advice}',
                'logic_type': 'spending_summary',
                'is_dynamic': True,
                'is_active': True
            },
            {
                'question': 'How much have I spent this month?',
                'category': 'SPENDING',
                'response_template': 'This month you have spent ₹{total} across {transaction_count} transactions. Your daily average is ₹{daily_avg}. {advice}',
                'logic_type': 'spending_summary',
                'is_dynamic': True,
                'is_active': True
            },
            {
                'question': 'What is my total spending?',
                'category': 'SPENDING',
                'response_template': 'Your total spending is ₹{total} over {period_days} days with {transaction_count} transactions. Daily average: ₹{daily_avg}.',
                'logic_type': 'spending_summary',
                'is_dynamic': True,
                'is_active': True
            },
            
            # Category Analysis Questions
            {
                'question': 'Which category do I spend most on?',
                'category': 'ANALYSIS',
                'response_template': 'Your top spending category is {top_category} with ₹{top_amount} spent. Here\'s your category breakdown:\n{category_data}\n\n{advice}',
                'logic_type': 'category_analysis',
                'is_dynamic': True,
                'is_active': True
            },
            {
                'question': 'Show me my spending by category',
                'category': 'ANALYSIS',
                'response_template': 'Category-wise spending breakdown:\n{category_data}\n\nTop category: {top_category} (₹{top_amount}). {advice}',
                'logic_type': 'category_analysis',
                'is_dynamic': True,
                'is_active': True
            },
            {
                'question': 'What are my major expense categories?',
                'category': 'ANALYSIS',
                'response_template': 'Your major expense categories:\n{category_data}\n\nHighest spending: {top_category} with ₹{top_amount}. {advice}',
                'logic_type': 'category_analysis',
                'is_dynamic': True,
                'is_active': True
            },
            
            # Trend Analysis Questions
            {
                'question': 'How is my spending trend?',
                'category': 'TRENDS',
                'response_template': 'Your spending has {trend} by {percentage_change}% compared to the previous period. Current period: ₹{current_total}, Previous period: ₹{previous_total}.',
                'logic_type': 'trend_analysis',
                'is_dynamic': True,
                'is_active': True
            },
            {
                'question': 'Am I spending more or less than before?',
                'category': 'TRENDS',
                'response_template': 'Compared to the previous period, your spending has {trend} by {percentage_change}%. You spent ₹{current_total} now vs ₹{previous_total} before.',
                'logic_type': 'trend_analysis',
                'is_dynamic': True,
                'is_active': True
            },
            {
                'question': 'What is my spending pattern over time?',
                'category': 'TRENDS',
                'response_template': 'Your spending trend shows a {trend} of {percentage_change}%. Current: ₹{current_total}, Previous: ₹{previous_total}.',
                'logic_type': 'trend_analysis',
                'is_dynamic': True,
                'is_active': True
            },
            
            # Weekly Pattern Questions
            {
                'question': 'Show me my weekly spending pattern',
                'category': 'PATTERNS',
                'response_template': 'Your weekly spending: Total ₹{total}, Weekend: ₹{weekend_spending} ({weekend_percentage}%), Weekdays: ₹{weekday_spending}.',
                'logic_type': 'weekly_summary',
                'is_dynamic': True,
                'is_active': True
            },
            {
                'question': 'Do I spend more on weekends or weekdays?',
                'category': 'PATTERNS',
                'response_template': 'Weekend spending: ₹{weekend_spending} ({weekend_percentage}%), Weekday spending: ₹{weekday_spending}. Total weekly: ₹{total}.',
                'logic_type': 'weekly_summary',
                'is_dynamic': True,
                'is_active': True
            },
            
            # Budget Analysis Questions
            {
                'question': 'How am I doing with my budget?',
                'category': 'BUDGET',
                'response_template': 'Budget analysis: You\'ve spent ₹{total_spent} out of estimated ₹{estimated_budget} ({budget_usage}% used). Remaining: ₹{remaining_budget}.',
                'logic_type': 'budget_analysis',
                'is_dynamic': True,
                'is_active': True
            },
            {
                'question': 'Am I over budget?',
                'category': 'BUDGET',
                'response_template': 'Budget status: {budget_usage}% used. Spent: ₹{total_spent}, Budget: ₹{estimated_budget}, Remaining: ₹{remaining_budget}.',
                'logic_type': 'budget_analysis',
                'is_dynamic': True,
                'is_active': True
            },
            
            # Financial Tips (Static Questions)
            {
                'question': 'Give me tips to save money',
                'category': 'TIPS',
                'response_template': '💡 Money Saving Tips:\n• Track all expenses daily\n• Set a monthly budget and stick to it\n• Cook at home instead of ordering food\n• Use public transport when possible\n• Cancel unused subscriptions\n• Compare prices before big purchases',
                'logic_type': None,
                'is_dynamic': False,
                'is_active': True
            },
            {
                'question': 'How can I reduce my expenses?',
                'category': 'TIPS',
                'response_template': '🔧 Expense Reduction Strategies:\n• Review and cut unnecessary subscriptions\n• Plan meals and cook at home\n• Use cashback and discount apps\n• Buy generic brands instead of premium\n• Reduce impulse purchases by waiting 24 hours\n• Use energy-efficient appliances',
                'logic_type': None,
                'is_dynamic': False,
                'is_active': True
            },
            {
                'question': 'What are some budgeting tips?',
                'category': 'BUDGETING',
                'response_template': '📊 Budgeting Best Practices:\n• Follow the 50/30/20 rule (needs/wants/savings)\n• Use envelope method for categories\n• Review budget monthly\n• Set realistic goals\n• Track every expense\n• Build an emergency fund first',
                'logic_type': None,
                'is_dynamic': False,
                'is_active': True
            },
            {
                'question': 'How to build an emergency fund?',
                'category': 'FINANCIAL',
                'response_template': '🚨 Emergency Fund Building:\n• Start with ₹1000 as initial goal\n• Save 3-6 months of expenses\n• Keep it in a separate savings account\n• Automate transfers monthly\n• Use windfalls (bonus, tax refund)\n• Cut one expense category temporarily',
                'logic_type': None,
                'is_dynamic': False,
                'is_active': True
            },
            {
                'question': 'What are good investment options?',
                'category': 'FINANCIAL',
                'response_template': '💰 Investment Options (Consult advisor):\n• SIP in Mutual Funds\n• PPF for tax saving\n• ELSS for tax benefits\n• Fixed Deposits for safety\n• Gold ETFs for diversification\n• Start early for compound growth',
                'logic_type': None,
                'is_dynamic': False,
                'is_active': True
            },
            {
                'question': 'How to track expenses effectively?',
                'category': 'INSIGHTS',
                'response_template': '📱 Expense Tracking Tips:\n• Use this app daily\n• Categorize every transaction\n• Take photos of receipts\n• Set spending alerts\n• Review weekly summaries\n• Analyze patterns monthly',
                'logic_type': None,
                'is_dynamic': False,
                'is_active': True
            },
            {
                'question': 'What is the 50/30/20 rule?',
                'category': 'BUDGETING',
                'response_template': '📋 50/30/20 Budgeting Rule:\n• 50% - Needs (rent, groceries, utilities)\n• 30% - Wants (entertainment, dining out)\n• 20% - Savings & debt repayment\n\nExample: ₹50,000 income = ₹25,000 needs, ₹15,000 wants, ₹10,000 savings',
                'logic_type': None,
                'is_dynamic': False,
                'is_active': True
            },
            {
                'question': 'How to avoid impulse buying?',
                'category': 'TIPS',
                'response_template': '🛑 Avoid Impulse Buying:\n• Wait 24 hours before purchasing\n• Make shopping lists and stick to them\n• Unsubscribe from promotional emails\n• Use cash instead of cards\n• Ask "Do I really need this?"\n• Set spending limits on apps',
                'logic_type': None,
                'is_dynamic': False,
                'is_active': True
            },
            {
                'question': 'What are common money mistakes?',
                'category': 'INSIGHTS',
                'response_template': '⚠️ Common Money Mistakes:\n• Not having a budget\n• Ignoring small expenses\n• No emergency fund\n• Paying only minimum on credit cards\n• Not comparing prices\n• Lifestyle inflation with income increase',
                'logic_type': None,
                'is_dynamic': False,
                'is_active': True
            },
            {
                'question': 'How to save money on groceries?',
                'category': 'TIPS',
                'response_template': '🛒 Grocery Saving Tips:\n• Plan meals weekly\n• Make a shopping list\n• Buy seasonal produce\n• Use store loyalty programs\n• Compare unit prices\n• Buy in bulk for non-perishables\n• Avoid shopping when hungry',
                'logic_type': None,
                'is_dynamic': False,
                'is_active': True
            }
        ]

        created_count = 0
        updated_count = 0
        
        for q_data in questions:
            try:
                question, created = AiQuestion.objects.get_or_create(
                    question=q_data['question'],
                    defaults=q_data
                )
                if created:
                    created_count += 1
                    self.stdout.write(f"✅ Created: {question.question[:50]}...")
                else:
                    # Update existing question
                    for key, value in q_data.items():
                        setattr(question, key, value)
                    question.save()
                    updated_count += 1
                    self.stdout.write(f"🔄 Updated: {question.question[:50]}...")
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"❌ Error with question '{q_data['question'][:30]}...': {str(e)}"))

        self.stdout.write(self.style.SUCCESS(f'\n🎉 AI questions seeded successfully!'))
        self.stdout.write(self.style.SUCCESS(f'📊 Created: {created_count}, Updated: {updated_count}'))