import streamlit as st
import sqlite3
import json
from datetime import datetime
import anthropic
import os

# Seitenkonfiguration
st.set_page_config(
    page_title="Meine Rezept-App",
    page_icon="🥗",
    layout="wide"
)

# Datenbank initialisieren
def init_db():
    conn = sqlite3.connect('recipe_app.db')
    c = conn.cursor()
    
    # Tabelle für Lebensmittel
    c.execute('''CREATE TABLE IF NOT EXISTS foods
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT NOT NULL,
                  category TEXT,
                  calories REAL,
                  protein REAL,
                  carbs REAL,
                  fat REAL,
                  fiber REAL,
                  serving_size TEXT,
                  notes TEXT,
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    # Tabelle für generierte Rezepte
    c.execute('''CREATE TABLE IF NOT EXISTS recipes
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  title TEXT NOT NULL,
                  ingredients TEXT,
                  instructions TEXT,
                  servings INTEGER,
                  total_calories REAL,
                  total_protein REAL,
                  total_carbs REAL,
                  total_fat REAL,
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    # Tabelle für Ernährungsprofil
    c.execute('''CREATE TABLE IF NOT EXISTS profile
                 (id INTEGER PRIMARY KEY,
                  diet_type TEXT,
                  daily_calories INTEGER,
                  preferences TEXT,
                  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    conn.commit()
    conn.close()

# Lebensmittel hinzufügen
def add_food(name, category, calories, protein, carbs, fat, fiber, serving_size, notes):
    conn = sqlite3.connect('recipe_app.db')
    c = conn.cursor()
    c.execute('''INSERT INTO foods (name, category, calories, protein, carbs, fat, fiber, serving_size, notes)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
              (name, category, calories, protein, carbs, fat, fiber, serving_size, notes))
    conn.commit()
    conn.close()

# Alle Lebensmittel abrufen
def get_all_foods():
    conn = sqlite3.connect('recipe_app.db')
    c = conn.cursor()
    c.execute('SELECT * FROM foods ORDER BY category, name')
    foods = c.fetchall()
    conn.close()
    return foods

# Lebensmittel löschen
def delete_food(food_id):
    conn = sqlite3.connect('recipe_app.db')
    c = conn.cursor()
    c.execute('DELETE FROM foods WHERE id = ?', (food_id,))
    conn.commit()
    conn.close()

# Profil speichern/aktualisieren
def save_profile(diet_type, daily_calories, preferences):
    conn = sqlite3.connect('recipe_app.db')
    c = conn.cursor()
    c.execute('DELETE FROM profile')  # Nur ein Profil
    c.execute('''INSERT INTO profile (id, diet_type, daily_calories, preferences)
                 VALUES (1, ?, ?, ?)''',
              (diet_type, daily_calories, preferences))
    conn.commit()
    conn.close()

# Profil abrufen
def get_profile():
    conn = sqlite3.connect('recipe_app.db')
    c = conn.cursor()
    c.execute('SELECT * FROM profile WHERE id = 1')
    profile = c.fetchone()
    conn.close()
    return profile

# Rezept speichern
def save_recipe(title, ingredients, instructions, servings, nutrition):
    conn = sqlite3.connect('recipe_app.db')
    c = conn.cursor()
    c.execute('''INSERT INTO recipes (title, ingredients, instructions, servings,
                 total_calories, total_protein, total_carbs, total_fat)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
              (title, json.dumps(ingredients), instructions, servings,
               nutrition.get('calories', 0), nutrition.get('protein', 0),
               nutrition.get('carbs', 0), nutrition.get('fat', 0)))
    conn.commit()
    conn.close()

# Gespeicherte Rezepte abrufen
def get_saved_recipes():
    conn = sqlite3.connect('recipe_app.db')
    c = conn.cursor()
    c.execute('SELECT * FROM recipes ORDER BY created_at DESC')
    recipes = c.fetchall()
    conn.close()
    return recipes

# Rezept mit Claude API generieren
def generate_recipe_with_claude(selected_foods, profile_info, api_key):
    client = anthropic.Anthropic(api_key=api_key)
    
    # Lebensmittel-Informationen vorbereiten
    food_list = []
    for food in selected_foods:
        food_info = {
            'name': food[1],
            'category': food[2],
            'per_serving': {
                'calories': food[3],
                'protein': food[4],
                'carbs': food[5],
                'fat': food[6],
                'fiber': food[7]
            },
            'serving_size': food[8]
        }
        food_list.append(food_info)
    
    # Prompt erstellen
    prompt = f"""Erstelle ein kreatives, leckeres Rezept mit folgenden Zutaten:

{json.dumps(food_list, indent=2, ensure_ascii=False)}

Ernährungsprofil:
- Ernährungsform: {profile_info['diet_type']}
- Tägliches Kalorienziel: {profile_info['daily_calories']} kcal
- Präferenzen: {profile_info['preferences']}

Anforderungen:
1. Nutze NUR die oben genannten Lebensmittel (du darfst Gewürze, Kräuter, Wasser, Salz, Pfeffer ergänzen)
2. Das Rezept muss {profile_info['diet_type']} sein
3. Gib konkrete Mengen in Gramm an
4. Berechne die Gesamtnährwerte (Kalorien, Protein, Kohlenhydrate, Fett, Ballaststoffe)
5. Gib das Rezept als JSON zurück

JSON-Format:
{{
  "title": "Rezeptname",
  "servings": 1,
  "ingredients": [
    {{"name": "Zutat", "amount": 100, "unit": "g"}},
    ...
  ],
  "instructions": "Schritt-für-Schritt-Anleitung",
  "nutrition_per_serving": {{
    "calories": 450,
    "protein": 25,
    "carbs": 30,
    "fat": 20,
    "fiber": 8
  }},
  "cooking_time": "20 Minuten",
  "notes": "Tipps oder Varianten"
}}

Antworte NUR mit dem JSON, ohne Markdown-Formatierung oder zusätzlichen Text."""

    try:
        message = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=2000,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )
        
        response_text = message.content[0].text.strip()
        
        # Entferne mögliche Markdown-Formatierung
        if response_text.startswith('```json'):
            response_text = response_text[7:]
        if response_text.startswith('```'):
            response_text = response_text[3:]
        if response_text.endswith('```'):
            response_text = response_text[:-3]
        
        recipe_data = json.loads(response_text.strip())
        return recipe_data
        
    except Exception as e:
        st.error(f"Fehler bei der Rezeptgenerierung: {str(e)}")
        return None

# App initialisieren
init_db()

# Sidebar Navigation
st.sidebar.title("🥗 Meine Rezept-App")
page = st.sidebar.radio("Navigation", 
                        ["🏠 Start", 
                         "🥑 Lebensmittel verwalten", 
                         "✨ Rezept generieren",
                         "📚 Gespeicherte Rezepte",
                         "⚙️ Profil"])

# === STARTSEITE ===
if page == "🏠 Start":
    st.title("Willkommen bei deiner persönlichen Rezept-App! 🎉")
    
    st.markdown("""
    ### Was kann diese App?
    
    1. **Lebensmittel-Datenbank** 📊
       - Speichere deine Lieblingszutaten mit allen Nährwerten
       - Kategorisiere sie nach Typ (Protein, Gemüse, etc.)
    
    2. **KI-Rezeptgenerator** 🤖
       - Claude erstellt kreative Rezepte aus deinen Zutaten
       - Berücksichtigt deine Ernährungsform und Kalorienziele
       - Automatische Nährwertberechnung
    
    3. **Dein Ernährungsprofil** 👤
       - Vegan, Low-Carb, oder andere Präferenzen
       - Tägliches Kalorienziel
       - Persönliche Vorlieben
    
    ### Schnellstart:
    1. Gehe zu **⚙️ Profil** und richte dein Ernährungsprofil ein
    2. Füge in **🥑 Lebensmittel verwalten** deine Zutaten hinzu
    3. Generiere in **✨ Rezept generieren** deine ersten Rezepte!
    """)
    
    # Statistiken
    foods = get_all_foods()
    recipes = get_saved_recipes()
    
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Gespeicherte Lebensmittel", len(foods))
    with col2:
        st.metric("Generierte Rezepte", len(recipes))
    with col3:
        profile = get_profile()
        if profile:
            st.metric("Kalorienziel", f"{profile[2]} kcal")
        else:
            st.metric("Kalorienziel", "Nicht gesetzt")

# === LEBENSMITTEL VERWALTEN ===
elif page == "🥑 Lebensmittel verwalten":
    st.title("Lebensmittel-Datenbank")
    
    tab1, tab2 = st.tabs(["➕ Hinzufügen", "📋 Übersicht"])
    
    with tab1:
        st.subheader("Neues Lebensmittel hinzufügen")
        
        col1, col2 = st.columns(2)
        
        with col1:
            name = st.text_input("Name des Lebensmittels *", placeholder="z.B. Räuchertofu")
            category = st.selectbox("Kategorie", 
                                   ["Protein", "Gemüse", "Obst", "Kohlenhydrate", 
                                    "Fette & Öle", "Nüsse & Samen", "Milchalternativen", 
                                    "Gewürze & Saucen", "Sonstiges"])
            serving_size = st.text_input("Portionsgröße", placeholder="z.B. 100g")
        
        with col2:
            st.markdown("**Nährwerte pro Portion:**")
            calories = st.number_input("Kalorien (kcal)", min_value=0.0, step=1.0)
            protein = st.number_input("Protein (g)", min_value=0.0, step=0.1)
            carbs = st.number_input("Kohlenhydrate (g)", min_value=0.0, step=0.1)
            fat = st.number_input("Fett (g)", min_value=0.0, step=0.1)
            fiber = st.number_input("Ballaststoffe (g)", min_value=0.0, step=0.1)
        
        notes = st.text_area("Notizen (optional)", placeholder="z.B. Lieblingsmarke, Bezugsquelle...")
        
        if st.button("Lebensmittel speichern", type="primary"):
            if name:
                add_food(name, category, calories, protein, carbs, fat, fiber, serving_size, notes)
                st.success(f"✅ {name} wurde hinzugefügt!")
                st.rerun()
            else:
                st.error("Bitte gib mindestens einen Namen ein!")
    
    with tab2:
        st.subheader("Deine Lebensmittel")
        foods = get_all_foods()
        
        if foods:
            # Nach Kategorie gruppieren
            categories = {}
            for food in foods:
                cat = food[2] or "Ohne Kategorie"
                if cat not in categories:
                    categories[cat] = []
                categories[cat].append(food)
            
            for category, items in sorted(categories.items()):
                with st.expander(f"**{category}** ({len(items)} Lebensmittel)", expanded=True):
                    for food in items:
                        col1, col2, col3 = st.columns([3, 2, 1])
                        
                        with col1:
                            st.markdown(f"**{food[1]}**")
                            if food[9]:  # notes
                                st.caption(food[9])
                        
                        with col2:
                            st.caption(f"{food[8]} • {food[3]:.0f} kcal • "
                                     f"P: {food[4]:.1f}g • C: {food[5]:.1f}g • F: {food[6]:.1f}g")
                        
                        with col3:
                            if st.button("🗑️", key=f"del_{food[0]}"):
                                delete_food(food[0])
                                st.rerun()
        else:
            st.info("Noch keine Lebensmittel gespeichert. Füge welche hinzu!")

# === REZEPT GENERIEREN ===
elif page == "✨ Rezept generieren":
    st.title("Rezept generieren mit KI")
    
    # API Key Input
    api_key = st.text_input("Claude API Key", type="password", 
                           help="Dein Anthropic API Key (wird nicht gespeichert)")
    
    if not api_key:
        st.warning("⚠️ Bitte gib deinen Claude API Key ein, um Rezepte zu generieren.")
        st.markdown("""
        Du brauchst einen API Key von Anthropic:
        1. Gehe zu [console.anthropic.com](https://console.anthropic.com)
        2. Erstelle einen API Key
        3. Füge ihn oben ein
        """)
    else:
        # Profil prüfen
        profile = get_profile()
        if not profile:
            st.warning("⚠️ Bitte richte zuerst dein Ernährungsprofil unter **⚙️ Profil** ein!")
        else:
            foods = get_all_foods()
            
            if not foods:
                st.warning("⚠️ Du hast noch keine Lebensmittel gespeichert! Füge welche unter **🥑 Lebensmittel verwalten** hinzu.")
            else:
                st.subheader("Wähle deine Zutaten aus:")
                
                # Multiselect für Lebensmittel
                food_options = {f"{food[1]} ({food[2]})": food for food in foods}
                selected_names = st.multiselect(
                    "Welche Zutaten möchtest du verwenden?",
                    options=list(food_options.keys()),
                    help="Wähle mindestens 2 Zutaten aus"
                )
                
                selected_foods = [food_options[name] for name in selected_names]
                
                if len(selected_foods) >= 2:
                    # Ausgewählte Zutaten anzeigen
                    st.markdown("**Ausgewählte Zutaten:**")
                    cols = st.columns(len(selected_foods))
                    for i, food in enumerate(selected_foods):
                        with cols[i]:
                            st.caption(f"**{food[1]}**")
                            st.caption(f"{food[3]:.0f} kcal")
                    
                    st.divider()
                    
                    if st.button("🎨 Rezept generieren", type="primary", use_container_width=True):
                        with st.spinner("Claude kreiert dein Rezept... ✨"):
                            profile_info = {
                                'diet_type': profile[1],
                                'daily_calories': profile[2],
                                'preferences': profile[3] or ""
                            }
                            
                            recipe = generate_recipe_with_claude(selected_foods, profile_info, api_key)
                            
                            if recipe:
                                st.success("✅ Rezept erfolgreich generiert!")
                                
                                # Rezept anzeigen
                                st.markdown(f"## {recipe['title']}")
                                
                                col1, col2 = st.columns([2, 1])
                                
                                with col1:
                                    st.markdown("### 📝 Zutaten")
                                    st.markdown(f"*Für {recipe['servings']} Portion(en)*")
                                    for ing in recipe['ingredients']:
                                        st.markdown(f"- {ing['amount']}{ing['unit']} {ing['name']}")
                                    
                                    st.markdown("### 👨‍🍳 Zubereitung")
                                    st.write(recipe['instructions'])
                                    
                                    if 'notes' in recipe and recipe['notes']:
                                        st.markdown("### 💡 Tipps")
                                        st.info(recipe['notes'])
                                
                                with col2:
                                    st.markdown("### 📊 Nährwerte pro Portion")
                                    nutrition = recipe['nutrition_per_serving']
                                    
                                    st.metric("Kalorien", f"{nutrition['calories']:.0f} kcal")
                                    st.metric("Protein", f"{nutrition['protein']:.1f} g")
                                    st.metric("Kohlenhydrate", f"{nutrition['carbs']:.1f} g")
                                    st.metric("Fett", f"{nutrition['fat']:.1f} g")
                                    if 'fiber' in nutrition:
                                        st.metric("Ballaststoffe", f"{nutrition['fiber']:.1f} g")
                                    
                                    if 'cooking_time' in recipe:
                                        st.metric("Zubereitungszeit", recipe['cooking_time'])
                                
                                # Rezept speichern
                                if st.button("💾 Rezept speichern"):
                                    save_recipe(
                                        recipe['title'],
                                        recipe['ingredients'],
                                        recipe['instructions'],
                                        recipe['servings'],
                                        nutrition
                                    )
                                    st.success("Rezept gespeichert!")
                else:
                    st.info("👆 Wähle mindestens 2 Zutaten aus, um ein Rezept zu generieren.")

# === GESPEICHERTE REZEPTE ===
elif page == "📚 Gespeicherte Rezepte":
    st.title("Deine gespeicherten Rezepte")
    
    recipes = get_saved_recipes()
    
    if recipes:
        for recipe in recipes:
            with st.expander(f"**{recipe[1]}** - {recipe[10].split()[0]}", expanded=False):
                col1, col2 = st.columns([2, 1])
                
                with col1:
                    st.markdown("### Zutaten")
                    ingredients = json.loads(recipe[2])
                    for ing in ingredients:
                        st.markdown(f"- {ing['amount']}{ing['unit']} {ing['name']}")
                    
                    st.markdown("### Zubereitung")
                    st.write(recipe[3])
                
                with col2:
                    st.markdown("### Nährwerte")
                    st.metric("Portionen", recipe[4])
                    st.metric("Kalorien/Portion", f"{recipe[5]/recipe[4]:.0f} kcal")
                    st.metric("Protein", f"{recipe[6]/recipe[4]:.1f} g")
                    st.metric("Kohlenhydrate", f"{recipe[7]/recipe[4]:.1f} g")
                    st.metric("Fett", f"{recipe[8]/recipe[4]:.1f} g")
    else:
        st.info("Noch keine Rezepte gespeichert. Generiere welche unter **✨ Rezept generieren**!")

# === PROFIL ===
elif page == "⚙️ Profil":
    st.title("Dein Ernährungsprofil")
    
    profile = get_profile()
    
    st.markdown("### Ernährungseinstellungen")
    
    col1, col2 = st.columns(2)
    
    with col1:
        diet_type = st.selectbox(
            "Ernährungsform",
            ["Vegan", "Vegetarisch", "Pescetarisch", "Omnivor", "Low-Carb Vegan", 
             "Keto Vegan", "High-Protein Vegan"],
            index=4 if profile and "Low-Carb" in profile[1] else 0
        )
        
        daily_calories = st.number_input(
            "Tägliches Kalorienziel (kcal)",
            min_value=800,
            max_value=4000,
            value=profile[2] if profile else 1500,
            step=50
        )
    
    with col2:
        preferences = st.text_area(
            "Weitere Präferenzen",
            value=profile[3] if profile and profile[3] else "",
            placeholder="z.B. keine Pilze, mag es würzig, schnelle Rezepte...",
            height=100
        )
    
    if st.button("💾 Profil speichern", type="primary"):
        save_profile(diet_type, daily_calories, preferences)
        st.success("✅ Profil gespeichert!")
        st.rerun()
    
    # Profil-Übersicht
    if profile:
        st.divider()
        st.markdown("### Deine aktuellen Einstellungen")
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Ernährungsform", profile[1])
        with col2:
            st.metric("Kalorienziel", f"{profile[2]} kcal")
        with col3:
            st.metric("Letzte Aktualisierung", profile[4].split()[0])

# Footer
st.sidebar.divider()
st.sidebar.caption("Made with 🥗 by Claude & Streamlit")