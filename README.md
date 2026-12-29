# FixDoomfist
The purpose of this website is to spread awareness of gameplay issues that affect the Overwatch character called Doomfist.

# AI disclosure
AI was and is used to help with website styling and some components of Jekyll, as I don't have enough experience to do it in reasonable time without it. AI is **NOT** used in any aspects of bug research, writeup etc. English is not my first language, any help with grammar is appreciated.

# Structure
All the hero and bug pages are generated automatically using my own script in /scripts/. To add a bug you add it to the folder /scritps/bugs/ with all the necessary information and run the script. It should be (ID)\_(CATEGORY)\_(NAME).md, with ID being how gamebreaking it is (the higher the more).

# TODO

0. refactor generate.py
1. make actually good sorting in hero bug list
2. fully test the payload variation of camera ult camera lock
3. intended bugs:
    1. punch movement override
    2. no punch LOS checks between targets
    3. stalemate 180deg angles
    4. jetpack cat dumbass knockback reduction

# Credits

Big thanks to TeKrop for making overfast-api. My script uses it to automatically get up-to-date information about Overwatch heroes, including their portraits. Their Github: https://github.com/TeKrop/overfast-api


Font used: https://rubjo.github.io/victor-mono/
