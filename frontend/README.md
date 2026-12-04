# Dashboard – Real-Time Urban Mobility Intelligence

Tableau de bord Streamlit. Il ne lit que l'API REST, jamais les bases.

```bash
pip install -r frontend/requirements-python.txt
streamlit run frontend/app.py        # API attendue sur API_URL (http://localhost:8000)
```

## Contenu

- **7 indicateurs** : véhicules, disponibles, batterie moyenne, critiques (< 20 %),
  désactivés, réservés, autonomie moyenne. Ils suivent les filtres.
- **7 graphiques** : niveaux de batterie, autonomies, statuts, types (sélection filtrée) ;
  batterie moyenne, véhicules critiques, autonomie moyenne (évolution, flotte entière).
- **Carte** Folium : couleur selon la batterie, fiche au clic, groupes neutres au zoom faible.
- **Filtres** : seuil de batterie, autonomie, disponibilité, type, période de l'historique.
- **Bouton « Batterie < 20 % »**, actualisation manuelle et automatique (5 minutes),
  date de dernière ingestion.

## Choix et limites

- Les réponses de l'API sont mises en cache 60 secondes.
- Un véhicule a un seul statut dans le graphique : désactivé prime sur réservé.
- Lors des collectes observées, Dott ne publiait aucun véhicule désactivé ou réservé :
  ces indicateurs valent alors 0.
- Un seul type de véhicule (`dott_bicycle`) a été observé.
- Les fonds de carte viennent d'OpenStreetMap : le navigateur doit avoir accès à Internet.

## Organisation

| Fichier | Rôle |
|---|---|
| `app.py` | mise en page et interactions |
| `api_client.py` | appels à l'API |
| `data.py` | indicateurs, répartitions, filtres |
| `charts.py` | graphiques Plotly |
| `vehicle_map.py` | carte Folium |
