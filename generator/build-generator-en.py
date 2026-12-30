import os
import re
import json
import subprocess


# ============================================================
# EINSTELLUNGEN
# ============================================================

RECIPES_JS = "recipes-en.js"
GERMAN_RECIPES_JS = "recipes.js"
TEMPLATE_PATH = "templates/recipe-template-en.html"
OUTPUT_DIR = os.path.join("en", "recipes")


# ============================================================
# START
# ============================================================

print()
print("========================================")
print("   KITCHENBREEZE ENGLISH GENERATOR")
print("========================================")
print()


# ============================================================
# DATEIEN PRÜFEN
# ============================================================

for path in [RECIPES_JS, GERMAN_RECIPES_JS, TEMPLATE_PATH]:

    if not os.path.isfile(path):
        print("FEHLER: Datei nicht gefunden:")
        print(path)
        raise SystemExit(1)


# ============================================================
# JAVASCRIPT-DATEI AUSLESEN
# ============================================================

def load_recipes(js_file, variable_name, global_name):

    node_script = f"""
const fs = require("fs");

let content = fs.readFileSync("{js_file}", "utf8");

content = content.replace(
    "const {variable_name} =",
    "global.{global_name} ="
);

eval(content);

console.log(JSON.stringify(global.{global_name}));
"""

    result = subprocess.run(
        ["node", "-e", node_script],
        capture_output=True,
        text=True
    )

    if result.returncode != 0:
        print("FEHLER beim Auslesen von", js_file)
        print(result.stderr)
        raise SystemExit(1)

    try:
        recipes = json.loads(result.stdout)
    except json.JSONDecodeError:
        print("FEHLER: Ungültige Rezeptdaten in", js_file)
        print(result.stdout)
        raise SystemExit(1)

    if not isinstance(recipes, list):
        print("FEHLER: Die Rezeptdaten sind kein Array.")
        raise SystemExit(1)

    return recipes


print("Lese englische Rezepte ...")

en_recipes = load_recipes(
    RECIPES_JS,
    "RECIPES_EN",
    "RECIPES_EN"
)

print(len(en_recipes), "englische Rezepte gefunden.")


print("Lese deutsche Rezepte ...")

de_recipes = load_recipes(
    GERMAN_RECIPES_JS,
    "RECIPES",
    "RECIPES"
)

print(len(de_recipes), "deutsche Rezepte gefunden.")
print()


# ============================================================
# SLUG ERSTELLEN
# ============================================================

def create_slug(title):

    slug = str(title).lower()

    slug = (
        slug
        .replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
        .replace("ß", "ss")
    )

    slug = re.sub(
        r"[^a-z0-9\s-]",
        "",
        slug
    )

    slug = re.sub(
        r"\s+",
        "-",
        slug
    )

    slug = re.sub(
        r"-+",
        "-",
        slug
    )

    return slug.strip("-")


# ============================================================
# DEUTSCHE UND ENGLISCHE SLUGS ZUORDNEN
# ============================================================

german_slugs = {}

for recipe in de_recipes:

    if "id" in recipe and "title" in recipe:

        german_slugs[str(recipe["id"])] = create_slug(
            recipe["title"]
        )


english_slugs = {}

for recipe in en_recipes:

    if "id" in recipe and "title" in recipe:

        english_slugs[str(recipe["id"])] = create_slug(
            recipe["title"]
        )


german_to_english_slug = {}

for recipe_id, german_slug in german_slugs.items():

    if recipe_id in english_slugs:

        german_to_english_slug[german_slug] = (
            english_slugs[recipe_id]
        )


# ============================================================
# BILDPFADE BEIBEHALTEN
# ============================================================

def keep_image_path(path):

    if not isinstance(path, str):
        return path

    return path.strip()


# ============================================================
# REZEPTDATEN VORBEREITEN
# ============================================================

def prepare_english_recipe(recipe):

    recipe_copy = json.loads(
        json.dumps(recipe)
    )

    if "image" in recipe_copy:

        recipe_copy["image"] = keep_image_path(
            recipe_copy["image"]
        )

    steps = recipe_copy.get("steps", [])

    if isinstance(steps, list):

        for step in steps:

            if not isinstance(step, dict):
                continue

            images = step.get("images")

            if isinstance(images, list):

                step["images"] = [
                    keep_image_path(image)
                    for image in images
                ]

    # --------------------------------------------------------
    # REZEPTLINKS AUF ENGLISCHE SEITEN UMLEITEN
    # --------------------------------------------------------

    def replace_english_links(text):

        if not isinstance(text, str):
            return text

        pattern = r"\[\[([^|\]]+)\|([^\]]+)\]\]"

        def replace(match):

            german_slug = match.group(1).strip()
            title = match.group(2).strip()

            english_slug = german_to_english_slug.get(
                german_slug,
                german_slug
            )

            return (
                f'<a href="../{english_slug}.html">'
                f'{title}</a>'
            )

        return re.sub(
            pattern,
            replace,
            text
        )

    ingredients = recipe_copy.get("ingredients")

    if isinstance(ingredients, dict):

        for section, items in ingredients.items():

            if isinstance(items, list):

                recipe_copy["ingredients"][section] = [
                    replace_english_links(item)
                    for item in items
                ]

    elif isinstance(ingredients, list):

        recipe_copy["ingredients"] = [
            replace_english_links(item)
            for item in ingredients
        ]

    tips = recipe_copy.get("tips")

    if isinstance(tips, list):

        recipe_copy["tips"] = [
            replace_english_links(tip)
            for tip in tips
        ]

    return recipe_copy


# ============================================================
# ALLE ENGLISCHEN REZEPTE VORBEREITEN
# ============================================================

english_recipes_for_pages = []

for recipe in en_recipes:

    english_recipes_for_pages.append(
        prepare_english_recipe(recipe)
    )


all_english_recipes_data = json.dumps(
    english_recipes_for_pages,
    ensure_ascii=False,
    indent=4
)


# ============================================================
# TEMPLATE LADEN
# ============================================================

with open(
    TEMPLATE_PATH,
    "r",
    encoding="utf-8"
) as file:

    template_original = file.read()


placeholder = "<!-- RECIPE_DATA -->"

if placeholder not in template_original:

    print("FEHLER:")
    print("<!-- RECIPE_DATA --> fehlt im englischen Template.")
    raise SystemExit(1)


# ============================================================
# AUSGABEORDNER ERSTELLEN
# ============================================================

os.makedirs(
    OUTPUT_DIR,
    exist_ok=True
)


# ============================================================
# ENGLISCHE REZEPTSEITEN ERSTELLEN
# ============================================================

created_count = 0

for recipe in en_recipes:

    if "title" not in recipe:

        print("FEHLER: Englisches Rezept ohne Titel.")
        print(recipe)
        raise SystemExit(1)

    title = recipe["title"]
    slug = create_slug(title)

    if not slug:

        print("FEHLER: Ungültiger englischer Rezepttitel.")
        print(title)
        raise SystemExit(1)

    recipe_copy = prepare_english_recipe(recipe)

    filename = os.path.join(
        OUTPUT_DIR,
        f"{slug}.html"
    )

    template = template_original

    # --------------------------------------------------------
    # SPRACHWECHSEL
    # --------------------------------------------------------

    german_slug = german_slugs.get(
        str(recipe.get("id"))
    )

    if german_slug:

        template = re.sub(
            r'<a\b[^>]*id="languageDE"[^>]*>',
            f'<a href="../../recipes/{german_slug}.html" id="languageDE">',
            template,
            count=1
        )

    else:

        print(
            "WARNUNG: Keine deutsche Übersetzung für:",
            title
        )

        template = re.sub(
            r'<a\b[^>]*id="languageDE"[^>]*>',
            '<a href="../../index.html" id="languageDE">',
            template,
            count=1
        )

    template = re.sub(
        r'<a\b[^>]*id="languageEN"[^>]*>',
        f'<a href="./{slug}.html" class="active" id="languageEN">',
        template,
        count=1
    )

    # --------------------------------------------------------
    # REZEPTDATEN EINFÜGEN
    # --------------------------------------------------------

    recipe_data = json.dumps(
        recipe_copy,
        ensure_ascii=False,
        indent=4
    )

    replacement = f"""
<script>

const RECIPE_DATA = {recipe_data};

const RECIPES = {all_english_recipes_data};

</script>
"""

    template = template.replace(
        placeholder,
        replacement,
        1
    )

    # --------------------------------------------------------
    # HTML SCHREIBEN
    # --------------------------------------------------------

    with open(
        filename,
        "w",
        encoding="utf-8"
    ) as file:

        file.write(template)

    if not os.path.isfile(filename):

        print("FEHLER: Englische Seite nicht erstellt:")
        print(filename)
        raise SystemExit(1)

    created_count += 1

    print("ENGLISCH ERSTELLT:")
    print(filename)


# ============================================================
# ABSCHLUSS
# ============================================================

print()
print("========================================")
print("   ENGLISH GENERATOR ABGESCHLOSSEN")
print("========================================")
print()
print(created_count, "englische Rezeptseiten erstellt.")
print()
