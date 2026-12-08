"""
screen_review.py -- the REVIEW level: a short recap of Levels 1-3 and six
true/false questions (two per level), each drawn from a pool of four.

It is the Introduction screen with different content: the words live in
review_content.py. Passing it (70%, i.e. 5 of 6 correct) completes the game:
the padlock on the main menu opens and its LED blinks green.
"""

import review_content
from screen_intro import IntroScreen


class ReviewScreen(IntroScreen):
    LEVEL_ID = "review"
    KICKER, SUBTITLE = "REVIEW", "Final check"

    def content(self):
        return review_content.PAGES

    def pass_message(self):
        if self.save.all_complete:
            return "ALL LEVELS COMPLETE!\nTHE LOCK IS OPEN!"
        return "REVIEW PASSED!"
