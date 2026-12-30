import os
import re
import json
import subprocess


# ============================================================
# EINSTELLUNGEN
# ============================================================

RECIPES_JS = "recipes.js"
TEMPLATE_PATH = "templates/recipe-template.html"
OUTPUT_DIR = "recipes"
SITEMAP_PATH = "sitemap.xml"

BASE_URL = "https://kitchenbreeze.github.io/foodblog"


# ============================================================
# START
# ============================================================

print()
print("========================================")
print("       KITCHENBREEZE GENERATOR")
print("========================================")
print()


# ============================================================
# RECIPES.JS PRÜFEN
# ============================================================

if not os.path.isfile(RECIPES_JS):
    print("FEHLER:")
    print(f"{RECIPES_JS} wurde nicht gefunden.")
    print()
    raise SystemExit(1)


# ============================================================
# TEMPLATE PRÜFEN
# ============================================================

if not os.path.isfile(TEMPLATE_PATH):
    print("FEHLER:")
    print()
    print("Template nicht gefunden:")
    print(TEMPLATE_PATH)
    print()
    raise SystemExit(1)


# ============================================================
# RECIPES.JS MIT NODE AUSLESEN
# ============================================================

node_script = r"""
const fs = require("fs");

let content = fs.readFileSync("recipes.js", "utf8");

content = content.replace(
    "const RECIPES =",
    "global.RECIPES ="
);

eval(content);

console.log(JSON.stringify(global.RECIPES));
"""


print("Lese recipes.js ...")
print()


result = subprocess.run(
    ["node", "-e", node_script],
    capture_output=True,
    text=True
)


if result.returncode != 0:
    print("FEHLER beim Auslesen von recipes.js:")
    print()
    print(result.stderr)
    print()
    raise SystemExit(1)


# ============================================================
# RECIPES.JS IN PYTHON EINLESEN
# ============================================================

try:
    recipes = json.loads(result.stdout)
except json.JSONDecodeError:
    print("FEHLER:")
    print("recipes.js konnte nicht gelesen werden.")
    print()
    print(result.stdout)
    print()
    raise SystemExit(1)


if not isinstance(recipes, list):
    print("FEHLER:")
    print("RECIPES ist kein Array.")
    print()
    raise SystemExit(1)


print("RECIPES.JS ERFOLGREICH GELADEN")
print(f"{len(recipes)} Rezepte gefunden.")
print()


# ============================================================
# OUTPUT-ORDNER ERSTELLEN
# ============================================================

os.makedirs(
    OUTPUT_DIR,
    exist_ok=True
)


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
# BILDPFADE
#
# WICHTIG:
#
# recipes.js soll enthalten:
#
# image: "images/ananassalat.jpeg"
#
# Das Template macht daraus:
#
# ../images/ananassalat.jpeg
#
# Deshalb werden Bildpfade hier NICHT verändert.
# ============================================================

def keep_image_path(path):

    if not isinstance(path, str):
        return path

    return path.strip()


# ============================================================
# [[slug|Text]] IN HTML-LINK UMWANDELN
# ============================================================

def replace_recipe_links(text):

    if not isinstance(text, str):
        return text

    pattern = r"\[\[([^|\]]+)\|([^\]]+)\]\]"

    def replace(match):

        slug = match.group(1).strip()
        title = match.group(2).strip()

        return (
            f'<a href="../recipes/{slug}.html">'
            f'{title}'
            f'</a>'
        )

    return re.sub(
        pattern,
        replace,
        text
    )


# ============================================================
# REZEPT FÜR REZEPTSEITE VORBEREITEN
# ============================================================

def prepare_recipe_for_page(recipe):

    # Tiefe Kopie
    recipe_copy = json.loads(
        json.dumps(recipe)
    )


    # ========================================================
    # HAUPTBILD
    #
    # NICHT VERÄNDERN!
    # ========================================================

    if "image" in recipe_copy:

        recipe_copy["image"] = keep_image_path(
            recipe_copy["image"]
        )


    # ========================================================
    # SCHRITTBILDER
    #
    # NICHT VERÄNDERN!
    # ========================================================

    steps = recipe_copy.get(
        "steps",
        []
    )

    if isinstance(steps, list):

        for step in steps:

            if not isinstance(step, dict):
                continue

            images = step.get("images")

            if not isinstance(images, list):
                continue

            step["images"] = [
                keep_image_path(image)
                for image in images
            ]


    # ========================================================
    # ZUTATEN
    # ========================================================

    ingredients = recipe_copy.get(
        "ingredients"
    )


    if isinstance(
        ingredients,
        dict
    ):

        for section, items in ingredients.items():

            if not isinstance(items, list):
                continue

            recipe_copy["ingredients"][section] = [
                replace_recipe_links(item)
                for item in items
            ]


    elif isinstance(
        ingredients,
        list
    ):

        recipe_copy["ingredients"] = [
            replace_recipe_links(item)
            for item in ingredients
        ]


    # ========================================================
    # TIPPS
    # ========================================================

    tips = recipe_copy.get(
        "tips"
    )

    if isinstance(
        tips,
        list
    ):

        recipe_copy["tips"] = [
            replace_recipe_links(tip)
            for tip in tips
        ]


    return recipe_copy


# ============================================================
# ALLE REZEPTE FÜR RELATED RECIPES VORBEREITEN
# ============================================================

recipes_for_recipe_pages = []


for recipe in recipes:

    recipes_for_recipe_pages.append(
        prepare_recipe_for_page(recipe)
    )


all_recipes_data = json.dumps(
    recipes_for_recipe_pages,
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


# ============================================================
# PLACEHOLDER PRÜFEN
# ============================================================

placeholder = "<!-- RECIPE_DATA -->"


if placeholder not in template_original:

    print("FEHLER:")
    print()
    print(
        "<!-- RECIPE_DATA --> "
        "wurde in recipe-template.html nicht gefunden."
    )
    print()

    raise SystemExit(1)

# ============================================================
# ENGLISCHE REZEPT-SLUGS FÜR SPRACHWECHSEL LADEN
# ============================================================

english_slug_by_id = {}

if not os.path.isfile("recipes-en.js"):
    print("FEHLER: recipes-en.js wurde nicht gefunden.")
    raise SystemExit(1)

early_en_script = r"""
const fs = require("fs");

let content = fs.readFileSync("recipes-en.js", "utf8");

content = content.replace(
    "const RECIPES_EN =",
    "global.RECIPES_EN ="
);

eval(content);

console.log(JSON.stringify(global.RECIPES_EN));
"""

early_en_result = subprocess.run(
    ["node", "-e", early_en_script],
    capture_output=True,
    text=True
)

if early_en_result.returncode != 0:
    print("FEHLER beim Lesen der englischen Rezepte:")
    print(early_en_result.stderr)
    raise SystemExit(1)

early_en_recipes = json.loads(early_en_result.stdout)

for english_recipe in early_en_recipes:

    if "id" in english_recipe and "title" in english_recipe:

        english_slug_by_id[str(english_recipe["id"])] = create_slug(
            english_recipe["title"]
        )
# ============================================================
# REZEPTSEITEN ERSTELLEN
# ============================================================

created_count = 0


for recipe in recipes:


    # ========================================================
    # TITEL PRÜFEN
    # ========================================================

    if "title" not in recipe:

        print("FEHLER:")
        print("Ein Rezept besitzt keinen Titel.")
        print(recipe)
        print()

        raise SystemExit(1)


    title = recipe["title"]


    # ========================================================
    # SLUG
    # ========================================================

    slug = create_slug(title)


    if not slug:

        print("FEHLER:")
        print(
            f"Kein gültiger Dateiname für: {title}"
        )
        print()

        raise SystemExit(1)


    # ========================================================
    # REZEPTDATEN VORBEREITEN
    # ========================================================

    recipe_copy = prepare_recipe_for_page(
        recipe
    )


    # ========================================================
    # DATEINAME
    # ========================================================

    filename = os.path.join(
        OUTPUT_DIR,
        f"{slug}.html"
    )


    print("----------------------------------------")
    print("Rezept:")
    print(title)
    print()
    print("Datei:")
    print(filename)


    # ========================================================
    # TEMPLATE ZURÜCKSETZEN
    # ========================================================

    template = template_original

# SPRACHWECHSEL: DEUTSCHE SEITE

english_slug = english_slug_by_id.get(
    str(recipe.get("id"))
)

if english_slug:

    template = template.replace(
        '<a href="#" id="languageDE">',
        f'<a href="./{slug}.html" class="active" id="languageDE">'
    )

    template = template.replace(
        '<a href="#" id="languageEN">',
        f'<a href="../en/recipes/{english_slug}.html" id="languageEN">'
    )

else:
    print("WARNUNG: Keine englische Übersetzung für:", title)
    # ========================================================
    # RECIPE_DATA
    # ========================================================

    recipe_data = json.dumps(
        recipe_copy,
        ensure_ascii=False,
        indent=4
    )


    # ========================================================
    # JAVASCRIPT DATEN EINSETZEN
    # ========================================================

    replacement = f"""
<script>

const RECIPE_DATA = {recipe_data};

const RECIPES = {all_recipes_data};

</script>
"""


    template = template.replace(
        placeholder,
        replacement,
        1
    )


    # ========================================================
    # HTML SCHREIBEN
    # ========================================================

    with open(
        filename,
        "w",
        encoding="utf-8"
    ) as file:

        file.write(
            template
        )


    # ========================================================
    # PRÜFEN
    # ========================================================

    if not os.path.isfile(filename):

        print()
        print("FEHLER:")
        print("Datei wurde nicht erstellt:")
        print(
            os.path.abspath(filename)
        )
        print()

        raise SystemExit(1)


    created_count += 1


    print("OK - ERSTELLT:")
    print(
        os.path.abspath(filename)
    )


# ============================================================
# ENGLISCHE REZEPTSEITEN ERSTELLEN
# ============================================================

EN_RECIPES_JS = "recipes-en.js"
EN_OUTPUT_DIR = os.path.join("en", "recipes")

if not os.path.isfile(EN_RECIPES_JS):
    print("FEHLER: recipes-en.js wurde nicht gefunden.")
    raise SystemExit(1)

print()
print("Lese englische Rezepte ...")

en_node_script = r"""
const fs = require("fs");

let content = fs.readFileSync("recipes-en.js", "utf8");

content = content.replace(
    "const RECIPES_EN =",
    "global.RECIPES_EN ="
);

eval(content);

console.log(JSON.stringify(global.RECIPES_EN));
"""

en_result = subprocess.run(
    ["node", "-e", en_node_script],
    capture_output=True,
    text=True
)

if en_result.returncode != 0:
    print("FEHLER beim Auslesen von recipes-en.js:")
    print(en_result.stderr)
    raise SystemExit(1)

try:
    en_recipes = json.loads(en_result.stdout)
except json.JSONDecodeError:
    print("FEHLER: recipes-en.js konnte nicht gelesen werden.")
    print(en_result.stdout)
    raise SystemExit(1)

if not isinstance(en_recipes, list):
    print("FEHLER: RECIPES_EN ist kein Array.")
    raise SystemExit(1)

os.makedirs(EN_OUTPUT_DIR, exist_ok=True)

# Deutsche und englische Dateinamen einander zuordnen
german_slugs = {}

for german_recipe in recipes:
    if "id" in german_recipe and "title" in german_recipe:
        german_slugs[str(german_recipe["id"])] = create_slug(
            german_recipe["title"]
        )

english_slugs = {}

for english_recipe in en_recipes:
    if "id" in english_recipe and "title" in english_recipe:
        english_slugs[str(english_recipe["id"])] = create_slug(
            english_recipe["title"]
        )

german_to_english_slug = {}

for recipe_id, german_slug in german_slugs.items():
    if recipe_id in english_slugs:
        german_to_english_slug[german_slug] = english_slugs[recipe_id]


def prepare_english_recipe(recipe):

    recipe_copy = json.loads(json.dumps(recipe))

    if "image" in recipe_copy:
        recipe_copy["image"] = keep_image_path(
            recipe_copy["image"]
        )

    steps = recipe_copy.get("steps", [])

    if isinstance(steps, list):
        for step in steps:
            if isinstance(step, dict):
                images = step.get("images")

                if isinstance(images, list):
                    step["images"] = [
                        keep_image_path(image)
                        for image in images
                    ]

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

        return re.sub(pattern, replace, text)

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


english_recipes_for_pages = [
    prepare_english_recipe(recipe)
    for recipe in en_recipes
]

all_english_recipes_data = json.dumps(
    english_recipes_for_pages,
    ensure_ascii=False,
    indent=4
)

english_created_count = 0

for recipe in en_recipes:

    if "title" not in recipe:
        print("FEHLER: Englisches Rezept ohne Titel.")
        raise SystemExit(1)

    slug = create_slug(recipe["title"])

    if not slug:
        print("FEHLER: Ungültiger englischer Rezepttitel.")
        raise SystemExit(1)

    recipe_copy = prepare_english_recipe(recipe)

    filename = os.path.join(
        EN_OUTPUT_DIR,
        f"{slug}.html"
    )

    template = template_original
# SPRACHWECHSEL: ENGLISCHE SEITE

german_slug = german_slugs.get(
    str(recipe.get("id"))
)

if german_slug:

    template = template.replace(
        '<a href="#" id="languageDE">',
        f'<a href="../../recipes/{german_slug}.html" id="languageDE">'
    )

    template = template.replace(
        '<a href="#" id="languageEN">',
        f'<a href="./{slug}.html" class="active" id="languageEN">'
    )

else:
    print("WARNUNG: Keine deutsche Übersetzung für:", recipe["title"])


    # Englische Sprache und Pfade
    template = template.replace(
        '<html lang="de">',
        '<html lang="en">'
    )

    template = template.replace(
        'href="../logo1.png"',
        'href="../../logo1.png"'
    )

    template = template.replace(
        'href="../recipe-style.css"',
        'href="../../recipe-style.css"'
    )

    template = template.replace(
        'href="../home.css"',
        'href="../../home.css"'
    )

    template = template.replace(
        'src="../images/logo1.png"',
        'src="../../images/logo1.png"'
    )

    template = template.replace(
        'src="../${recipe.image}"',
        'src="../../${recipe.image}"'
    )

    template = template.replace(
        'src="../${image}"',
        'src="../../${image}"'
    )

    template = template.replace(
        'src="../${related.image}"',
        'src="../../${related.image}"'
    )

    # Englische Navigation
    template = template.replace(
        'href="../index.html"',
        'href="../../en/index.html"'
    )

    template = template.replace(
        'href="../rezepte.html"',
        'href="../../en/recipes.html"'
    )

    template = template.replace(
        'href="../zutatenfinder.html"',
        'href="../../en/ingredients-finder.html"'
    )

    template = template.replace(
        'href="../favoriten.html"',
        'href="../../en/favorites.html"'
    )

    template = template.replace(
        'href="../wochenplan.html"',
        'href="../../en/meal-planner.html"'
    )

    # Englische Beschriftungen
    translations = {
        "Menü öffnen": "Open menu",
        "Startseite": "Home",
        "Rezepte": "Recipes",
        "Zutatenfinder": "Ingredient Finder",
        "Favoriten": "Favorites",
        "Wochenplan": "Meal Planner",
        "Rezept nicht gefunden": "Recipe not found",
        "Zurück zum Zutatenfinder": "Back to Ingredient Finder",
        "Zur Rezeptsammlung": "Back to Recipes",
        "Zubereitung": "Instructions",
        "Zutaten": "Ingredients",
        "Zubereitung<br>": "Preparation<br>",
        "Kochen<br>": "Cooking<br>",
        "Backen<br>": "Baking<br>",
        "Gehzeit<br>": "Rising time<br>",
        "Ruhen<br>": "Resting time<br>",
        "Abkühlen<br>": "Cooling time<br>",
        "Gesamt<br>": "Total time<br>",
        "Schwierigkeit:": "Difficulty:",
        "💡 Tipps": "💡 Tips",
        "❤️ Das könnte dich auch interessieren":
            "❤️ You might also like",
        "Eine Portion weniger": "One portion less",
        "Eine Portion mehr": "One portion more",
        "Portionen": "Servings",
        "Gespeichert": "Saved",
        "Favorit": "Favorite"
    }

    for german_text, english_text in translations.items():
        template = template.replace(
            german_text,
            english_text
        )

    # Englischen Zurück-Link verwenden
    template = template.replace(
        'return "../zutatenfinder.html";',
        'return "../../en/recipes.html";'
    )

    template = template.replace(
        '? `../rezepte.html?${query}`',
        '? `../../en/recipes.html?${query}`'
    )

    template = template.replace(
        ': "../rezepte.html";',
        ': "../../en/recipes.html";'
    )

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
        "<!-- RECIPE_DATA -->",
        replacement,
        1
    )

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

    english_created_count += 1

    print("ENGLISCH ERSTELLT:")
    print(filename)

print()
print(f"{english_created_count} englische Rezeptseiten erstellt.")

# ============================================================
# SITEMAP ERSTELLEN
# ============================================================

sitemap_lines = [

    '<?xml version="1.0" encoding="UTF-8"?>',

    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',

    "",

    "    <url>",

    f"        <loc>{BASE_URL}/</loc>",

    "    </url>",

    ""

]


# ============================================================
# REZEPTSEITEN IN SITEMAP
# ============================================================

for recipe in recipes:

    slug = create_slug(
        recipe["title"]
    )


    sitemap_lines.extend([

        "    <url>",

        (
            "        <loc>"
            f"{BASE_URL}/recipes/{slug}.html"
            "</loc>"
        ),

        "    </url>",

        ""

    ])


# ============================================================
# ENGLISCHE REZEPTSEITEN IN SITEMAP
# ============================================================

for recipe in en_recipes:

    slug = create_slug(recipe["title"])

    sitemap_lines.extend([

        "    <url>",

        (
            "        <loc>"
            f"{BASE_URL}/en/recipes/{slug}.html"
            "</loc>"
        ),

        "    </url>",

        ""

    ])

# ============================================================
# SITEMAP SCHLIESSEN
# ============================================================

sitemap_lines.append(
    "</urlset>"
)


# ============================================================
# SITEMAP SPEICHERN
# ============================================================

with open(
    SITEMAP_PATH,
    "w",
    encoding="utf-8"
) as file:

    file.write(
        "\n".join(
            sitemap_lines
        )
    )


# ============================================================
# FERTIG
# ============================================================

print()

print("========================================")
print("   GENERATOR ERFOLGREICH ABGESCHLOSSEN")
print("========================================")

print()

print(
    f"{created_count} Rezeptseiten erstellt."
)

print()

print(
    f"Sitemap erstellt: {SITEMAP_PATH}"
)

print()

print("Bildpfade wurden NICHT verändert.")
print("Hauptbilder und Schrittbilder berücksichtigt.")

print()

print("========================================")


