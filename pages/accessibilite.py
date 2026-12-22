"""Déclaration d'accessibilité (הצהרת נגישות), exigée par la réglementation israélienne
(תקנות שוויון זכויות לאנשים עם מוגבלות (התאמות נגישות לשירות), התשע"ג-2013)."""

import html
import json

import streamlit as st

from components import theme
from core import donnees

theme.etroite()

with open(donnees.DOSSIER_DATA / "accessibilite.json", encoding="utf-8") as f:
    infos = json.load(f)


def champ(cle: str) -> str:
    return html.escape(infos.get(cle) or "") or "<i>à compléter / יש להשלים</i>"


theme.entete("Accessibilité", "Déclaration d'accessibilité · הצהרת נגישות")

if not (infos.get("coordinateur_nom") and infos.get("coordinateur_email")):
    st.warning(
        "Les coordonnées du responsable accessibilité ne sont pas encore renseignées "
        "(fichier data/accessibilite.json)."
    )

st.markdown(
    f"""
<div lang="he" dir="rtl">
<h2>הצהרת נגישות</h2>
<p>אנחנו רוצים שכל אחד, כולל אנשים עם מוגבלות, יוכל להשתמש באפליקציה „סל השבוע".
עבדנו כדי שהאפליקציה תעמוד בתקן הישראלי <b>ת"י 5568</b> ברמה <b>AA</b>
(המבוסס על הנחיות WCAG), לפי תקנות שוויון זכויות לאנשים עם מוגבלות (התאמות נגישות לשירות), התשע"ג-2013.</p>

<h3>מה עשינו</h3>
<ul>
<li>ניגודיות צבעים של 4.5:1 לפחות לכל הטקסטים (נבדק בכלי axe).</li>
<li>אפשר להשתמש באפליקציה רק עם מקלדת, והפוקוס תמיד נראה בבירור.</li>
<li>קישור „דילוג לתוכן הראשי" בתחילת כל עמוד.</li>
<li>שפת העמוד מוגדרת, וכתובות בעברית מסומנות כעברית, לטובת קוראי מסך.</li>
<li>אייקונים וקישוטים מוסתרים מקוראי מסך; לכל כפתור יש שם ברור.</li>
<li>כותרות מסודרות בכל עמוד.</li>
<li>מידע לא מועבר רק בצבע (למשל: מצב התקציב כתוב גם במילים).</li>
<li>קישורים שנפתחים בחלון חדש מסומנים ככאלה.</li>
<li>האפליקציה מתאימה לטלפון ולהגדלת טקסט, ומכבדת את ההגדרה „הפחתת תנועה".</li>
</ul>

<h3>מה עוד לא נגיש במלואו</h3>
<ul>
<li>ממשק האפליקציה בצרפתית בלבד (שמות המוצרים מופיעים גם בעברית).</li>
<li>חלק מהרכיבים מגיעים מספריית Streamlit, ואין לנו שליטה מלאה עליהם.</li>
<li>מפות Google הן שירות חיצוני, והנגישות שלהן באחריות Google.</li>
<li>האפליקציה עדיין לא נבדקה על ידי מורשה נגישות. זו גרסת הדגמה של פרויקט סטודנטים.</li>
</ul>

<h3>דרכים חלופיות לקבלת המידע</h3>
<p>אם משהו באפליקציה אינו נגיש לכם, פנו אלינו (פרטים למטה) ונשלח לכם את תפריט השבוע ואת רשימת הקניות
בפורמט נגיש, כטקסט פשוט או בדוא"ל. את רשימת הקניות אפשר גם להוריד בעצמכם כקובץ טקסט מעמוד „Courses".</p>

<h3>רכז/ת נגישות</h3>
<p>נתקלתם בבעיית נגישות? נשמח לשמוע ולתקן.<br>
שם: {champ("coordinateur_nom")}<br>
דוא"ל: {champ("coordinateur_email")}<br>
טלפון: {champ("coordinateur_telephone")}</p>
<p>תאריך עדכון ההצהרה: {champ("date_mise_a_jour")}</p>
</div>
""",
    unsafe_allow_html=True,
)

st.divider()
st.markdown(
    f"""
<div lang="fr">
<h2>Résumé en français</h2>
<p>Nous visons la norme israélienne <b>IS 5568, niveau AA</b> (fondée sur les règles WCAG).
Mesures prises : contrastes d'au moins 4,5:1 vérifiés avec l'outil axe, navigation complète au
clavier avec focus visible, lien « Aller au contenu », langue de la page déclarée et adresses en
hébreu marquées comme telles, icônes décoratives cachées aux lecteurs d'écran, boutons nommés,
titres structurés, information jamais donnée par la seule couleur, liens « nouvel onglet » signalés,
respect du réglage « réduire les animations ».</p>
<p><b>Limites connues :</b> interface en français uniquement ; certains composants Streamlit hors de notre contrôle ; Google Maps est un service
externe ; pas encore d'audit par un expert certifié (מורשה נגישות) : c'est une démo étudiante.</p>
<p><b>Moyens alternatifs :</b> si une partie de l'application n'est pas accessible pour vous, contactez-nous :
nous vous enverrons le menu de la semaine et la liste de courses en format accessible (texte simple ou
e-mail). La liste de courses peut aussi être téléchargée en fichier texte depuis la page « Courses ».</p>
<p><b>Contact accessibilité :</b> {champ("coordinateur_nom")} · {champ("coordinateur_email")}
· {champ("coordinateur_telephone")}<br>Mise à jour : {champ("date_mise_a_jour")}</p>
</div>
""",
    unsafe_allow_html=True,
)
