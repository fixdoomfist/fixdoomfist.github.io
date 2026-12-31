import logging
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import requests
import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = Path(ROOT_DIR, "assets")
ASSETS_IMAGE_DIR = Path(ROOT_DIR, "assets", "images", "heroes")
BACKEND_DIR = Path(ROOT_DIR, ".backend")
DATA_DIR = Path(ROOT_DIR, "_data")
BUGS_DIR = Path(ROOT_DIR, "_bugs")
SASS_DIR = Path(ROOT_DIR, "_sass")

LOG_VERBOSITY = logging.INFO

total_bug_count = 0

logging.basicConfig(
    level = LOG_VERBOSITY,
    format = "%(asctime)s %(levelname)s %(message)s",  # idk AI told me to do this
    handlers = [logging.StreamHandler()],
)

log = logging.getLogger(__name__)

# error handling (ai written)
def hook(exc_type, exc_value, exc_tb):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_tb)
        return
    log.critical("uncaught exception", exc_info=(exc_type, exc_value, exc_tb))

sys.excepthook = hook

# this sorts bugs numerically. the number in files represent the rank of the bug (i.e. how game-breaking it is).
files = sorted(
    Path(BACKEND_DIR, "bugs").iterdir(),
    key=lambda p: int("".join(filter(str.isdigit, p.name)) or 0),
)

# used for ranking bugs in their individual categories.
count_dict = {
    "total": 0,
    "block": 0,
    "punch": 0,
    "slam": 0,
    "ult": 0,
    "intended": 0,
    "unsolved": 0,
}

HERO_PAGE_TEMPLATE = \
"""---
layout: hero_bugs
title: "FixDoomfist | {hero_name} bugs"
permalink: "/heroes/{hero_name}/"
name: "{hero_name}"
role: "{hero_role}"
portrait: "{hero_portrait}"
---"""

SASS_BUG_DATA_TEMPLATE = \
"""$bug-count: (
    punch: {count_dict_punch},
    block: {count_dict_block},
    slam: {count_dict_slam},
    ult: {count_dict_ult},
);

$abilities: punch, block, slam, ult;"""

CHANGELOG_TEMPLATE = \
"""---
date: {time}
title: Example
---

"""

def fetch_hero_data(download_status):
    log.info("Connecting to overfast-api...")
    response = requests.get("https://overfast-api.tekrop.fr/heroes")

    if response.status_code == 200:
        data = response.json()
        log.debug("returned overfast-api data: %s", data)
        hero_count = len(data)
        data_yaml, hero_names = [], []
        for hero in data:
            log.debug(f"Gathering data: {hero['name']}")
            data_yaml.append({
                "name": hero['name'],
                "portrait": fr"/assets/images/heroes/{hero['name']}.png",
                "role": hero['role'],
                "bug_count": 0,
            })
            hero_names.append(hero['name'])

            if download_status.lower() == "yes":
                url = hero['portrait']
                ext = url[url.rfind("."):] if "." in url else ""
                log.debug(f"Downloading: {hero['name']}.png")
                response = requests.get(url)
                Path(ASSETS_IMAGE_DIR, f"{hero['name']}{ext}").write_bytes(response.content)
        return data_yaml, hero_names, hero_count
    else:
        log.critical("overfast-api returned code: %s", response.status_code)
        raise SystemExit(1)


def rebuild_hero_pages(data_yaml, hero_names):
    log.info("Rebuilding hero pages...")
    total_bug_count = 0

    for hero in data_yaml:
        filename = Path(ROOT_DIR, "_heroes", f"{hero['name']}.html")

        page = HERO_PAGE_TEMPLATE.format(
            hero_name = hero['name'],
            hero_role = hero['role'],
            hero_portrait = hero['portrait']
        )

        for file in files:
            bug = file.read_text()
            if bug.startswith('---'):
                # splitting front matter and processing it as yaml
                bug_text = bug.split('---')
                yaml_data = yaml.safe_load(bug_text[1])
                file_name = file.name
                file_tags = file_name.split('_')
                bugged_ability = file_tags[1]

                # yes its messy. but it works so i dont careee i love it
                if hero['name'] in yaml_data['heroes'] and bugged_ability not in ['intended', 'unsolved']:
                    data_yaml[hero_names.index(hero['name'])]['bug_count'] += yaml_data['heroes'].count(hero['name'])
                    total_bug_count += yaml_data['heroes'].count(hero['name'])

                # simple check for wrong hero names. this is how i found out that the word "Soldier" is typed like that and not "Solider". Wrote it like "Solider" for my whole 18 years of existance btw
                if type(yaml_data['heroes']) == str:
                    if yaml_data['heroes'] not in hero_names and yaml_data['heroes'] != "All heroes":
                        log.error("Hero name not recognized: %s", yaml_data['heroes'])
                else:
                    for current_hero in yaml_data['heroes']:
                        if current_hero not in hero_names:
                            log.error("Hero name not recognized: %s", current_hero)

        filename.write_text(page)
    return total_bug_count


def rebuild_bug_pages(hero_count):
    log.info("Deleting old bug pages...")

    for f in Path(BUGS_DIR).rglob("*.md"):
        f.unlink()

    log.info("Rebuilding bug pages...")

    for file in files:
        bug = file.read_text()
        if bug.startswith('---'):
            # splitting front matter and processing it as yaml
            bug_text = bug.split('---')
            yaml_data = yaml.safe_load(bug_text[1])
            text = bug_text[2]

            # splitting file name to get category and id
            file_name = file.name
            file_tags = file_name.split('_')
            file_id = file_tags[0]
            bugged_ability = file_tags[1]
            count_dict[bugged_ability] += 1

            # permalink from category
            permalink_path_md = '-'.join(file_tags[2:])
            permalink_final = permalink_path_md.split(".")[0]

            # adding yaml data that i cant be arsed to make in liquid (whole reason this script exists)
            yaml_data['permalink'] = fr"/bugs/{bugged_ability}/{permalink_final}/"
            yaml_data['id'] = file_id
            yaml_data['layout'] = "bug_wiki"
            yaml_data['ability_rank'] = count_dict[bugged_ability]
            if type(yaml_data['heroes']) == str:
                if yaml_data['heroes'] == "All heroes":
                    yaml_data['heroes_affected'] = hero_count
                else:
                    yaml_data['heroes_affected'] = 1
            else:
                yaml_data['heroes_affected'] = len(set(yaml_data['heroes']))

            # dont count bugs in these categories to the total count
            if bugged_ability not in ['intended', 'unsolved']:
                count_dict['total'] += 1
                yaml_data['total_rank'] = count_dict['total']

            final_yaml = yaml.dump(yaml_data, allow_unicode=True, default_flow_style=False)
            output = f"---\n{final_yaml}---{text}"

            # writing
            if Path(BUGS_DIR, bugged_ability).is_dir():
                Path(BUGS_DIR, bugged_ability, file_name).write_text(output)
            else:
                log.critical("Bug category does not have a directory in _bugs: %s", f'{ROOT_DIR}/_bugs/{bugged_ability}/{file_name}')
                raise SystemExit(1)
    return count_dict


def write_bug_data(count_dict, hero_count, data_yaml):
    unique_bug_count = count_dict['total']

    log.info("Calculating absurd bug counts...")

    jump_in_stun_count = hero_count - 1  # jetpack cat cannot jump
    melee_stagger_count = hero_count - 3  # brig and rein dont have melee, and zen melee doesn't reproduce the bug
    stair_spot_count = 62 * hero_count  # if i counted correctly, there are 62 known stair spots. every hero (afaik) can connect with them. so.... yea a lot of bugs
    absurd_bug_count = total_bug_count + jump_in_stun_count + melee_stagger_count
    ridiculous_bug_count = absurd_bug_count + stair_spot_count

    log.info("Writing bug data...")

    bug_yaml_data = {
        "hero_count": hero_count,
        "bug_count": total_bug_count,
        "jump_in_stun_count": jump_in_stun_count,
        "melee_stagger_count": melee_stagger_count,
        "stair_spot_count": stair_spot_count,
        "unique_bug_count": unique_bug_count,
        "absurd_bug_count": absurd_bug_count,
        "ridiculous_bug_count": ridiculous_bug_count,
    }

    with Path(DATA_DIR, "stats.yml").open("w") as f:
        yaml.dump(bug_yaml_data, f, allow_unicode=True, sort_keys=False)


    sass_bug_data = SASS_BUG_DATA_TEMPLATE.format(
        count_dict_punch = count_dict['punch'],
        count_dict_block = count_dict['block'],
        count_dict_slam = count_dict['slam'],
        count_dict_ult = count_dict['ult']
    )

    Path(SASS_DIR, "stats.scss").write_text(sass_bug_data)

    with Path(DATA_DIR, "heroes.yml").open("w") as f:
        yaml.dump(data_yaml, f, allow_unicode=True, sort_keys=False, default_flow_style=False)


# generate changelog in _changelog. only do before commits
def generate_changelog():
    bugs = [str(x) for x in list(files)]
    fixed = str(Path(BACKEND_DIR, "fixed_bugs").iterdir())
    deleted = str(Path(BACKEND_DIR, "archive").iterdir())

    # check upstream for new files
    upstream_bugs = subprocess.run(["git", "ls-tree", "--name-only", "origin/main", "--", fr"{ROOT_DIR!s}/scripts/bugs/"], capture_output=True, text=True, check=False)
    upstream_bugs_list = [fr"{ROOT_DIR!s}/scripts/{x}" for x in upstream_bugs.stdout.split("\n") if x]
    upstream_fixed = subprocess.run(["git", "ls-tree", "--name-only", "origin/main", "--", fr"{ROOT_DIR!s}/scripts/fixed_bugs/"], capture_output=True, text=True, check=False)
    upstream_fixed_list = [fr"{ROOT_DIR!s}/scripts/{x}" for x in upstream_fixed.stdout.split("\n") if x]
    upstream_deleted = subprocess.run(["git", "ls-tree", "--name-only", "origin/main", "--", fr"{ROOT_DIR!s}/scripts/archive/"], capture_output=True, text=True, check=False)
    upstream_deleted_list = [fr"{ROOT_DIR!s}/scripts/{x}" for x in upstream_deleted.stdout.split("\n") if x]

    # compare
    new_files = list(set(bugs) - set(upstream_bugs_list))
    removed_files = list(set(upstream_bugs_list) - set(bugs))

    fixed_bugs = list(set(fixed) - set(upstream_fixed_list))
    deleted_bugs = list(set(deleted) - set(upstream_deleted_list))

    renamed_files = {x: y for x in new_files for y in removed_files if x.split("/")[-1].split("_")[1:] == y.split("/")[-1].split("_")[1:]}

    fixed_final = [y for x in removed_files for y in fixed_bugs if x.split("/")[-1].split("_")[1:] == y.split("/")[-1].split("_")[1:]]
    new_files_final = [x for x in new_files if x not in renamed_files]
    deleted_files_final = [y for x in removed_files for y in deleted_bugs if x.split("/")[-1].split("_")[1:] == y.split("/")[-1].split("_")[1:]]

    log.info("Files fixed: %s", fixed_final)
    log.info("Files added: %s", new_files_final)
    log.info("Files deleted: %s", deleted_files_final)
    log.info("Files renamed: %s", renamed_files)  # for now unused, just in case

    time = datetime.now()
    file_name_time_format = time.strftime("%d_%m_%y")
    yaml_time_format = time.strftime("%Y-%m-%d %H:%M:%S")

    changelog = CHANGELOG_TEMPLATE.format(time = yaml_time_format)
    first = True
    if fixed_final:
        first = False
        changelog += "**Fixed bugs:**"
        for fix in fixed_final:
            with open(fix, "r") as f:
                bug = f.read()
                bug_text = bug.split('---')
                yaml_data = yaml.safe_load(bug_text[1])
                name = yaml_data["short_name"]
                changelog += f"\n- {name}."
    if new_files_final:
        if not first:
            changelog += "\n\n"
        first = False
        changelog += "**Added bugs:**"
        for add in new_files_final:
            with open(add, "r") as f:
                bug = f.read()
                bug_text = bug.split('---')
                yaml_data = yaml.safe_load(bug_text[1])
                name = yaml_data["short_name"]
                file_split = add.split('/')
                file_name = file_split[-1]
                file_tags = file_name.split('_')
                permalink_path_md = '-'.join(file_tags[2:])
                permalink_final = permalink_path_md.split(".")[0]
                changelog += f"\n- [{name}]({fr"/bugs/{file_tags[1]}/{permalink_final}/"})."
    if deleted_files_final:
        if not first:
            changelog += "\n\n"
        first = False
        changelog += "**Removed bugs:**"
        for dlt in deleted_files_final:
            with open(dlt, "r") as f:
                bug = f.read()
                bug_text = bug.split('---')
                yaml_data = yaml.safe_load(bug_text[1])
                name = yaml_data["short_name"]
                file_split = dlt.split('/')
                file_name = file_split[-1]
                file_tags = file_name.split('_')
                permalink_path_md = '-'.join(file_tags[2:])
                permalink_final = permalink_path_md.split(".")[0]
                changelog += f"\n- {name}."

    log.debug("changelog: %s", changelog)

    # write n shi
    if changelog != CHANGELOG_TEMPLATE:
        file_name = Path(ROOT_DIR, "_changelog", f"{file_name_time_format}.md")
        if Path(file_name).exists():
            count = 1
            while Path(file_name).exists():
                count += 1
                file_name = Path(ROOT_DIR, "_changelog", f"{file_name_time_format}_{count}.md")
        file_name.write_text(changelog)

        log.info(f"Changelog template written as {file_name}")
    else:
        log.info("Derek Pope - Nothing Changed")


if __name__ == "__main__":
    download_status = input("Redownload hero portraits? (y/N) ")
    data_yaml, hero_names, hero_count = fetch_hero_data(download_status)
    total_bug_count = rebuild_hero_pages(data_yaml, hero_names)
    count_dict = rebuild_bug_pages(hero_count)
    write_bug_data(count_dict, hero_count, data_yaml)
    changelog_input = input("Generate changelog? (y/N) ")
    if changelog_input.lower() == "yes":
        generate_changelog()
