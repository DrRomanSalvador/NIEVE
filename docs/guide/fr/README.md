# Guide NIEVE — français

**État éditorial :** brouillon traduit automatiquement ; aucune révision humaine enregistrée.

## 1. Premiers pas
Ouvrir le visualiseur NIEVE. Sélectionner Formigal ou Panticosa. Vérifier la bannière réseau, l'état de persistance et l'avertissement expérimental. Choisir une source et un horizon avant d'interpréter un résultat. Le mode démonstration doit afficher EXEMPLE – NON RÉEL.

## 2. Lire le visualiseur et la carte
Le catalogue répertorie les pistes du domaine du modèle. La carte ne doit dessiner que les géométries dont la provenance et le statut de publication sont documentés. L'API renvoie une GeoJSON FeatureCollection vide avec meta.status=no_geometry tant qu'un jeu de géométries accepté n'existe pas. Ne pas ajouter de tracés dessinés à la main ou synthétiques.

## 3. Niveaux de criblage et ce qu'ils NE signifient PAS
Les niveaux de criblage sont des catégories internes qui organisent l'examen des signaux. Ils ne représentent ni les conditions d'une piste, ni une décision opérationnelle, ni une observation officielle, ni une instruction. Ne pas déduire l'état d'une piste d'une couleur, d'une probabilité ou d'une sortie du modèle.

## 4. Données et limites
Classes de preuve : MODELADO, SATELITE, MEDIDA_ESTACION_PUBLICA, MEDIDA_ESTACION_CLIENTE, OSM et FIXTURE. Les conserver séparées. Une prévision météorologique n'est pas une mesure de station. Une observation sectorielle n'est pas une mesure individuelle de piste. Le GPS décrit un parcours ; il ne mesure ni l'épaisseur ni la densité de neige. Un MNT décrit l'altitude du terrain, pas la surface de neige. Sentinel-1/2 ne fournit pas à lui seul une épaisseur de neige étalonnée.

Chaque géométrie publiable doit inclure provenance, license, fetched_at, sha256, geometry_status et positional_accuracy_m. Publier la précision positionnelle uniquement si une source traçable la quantifie. Sinon, l'indiquer comme absente ou non vérifiée.

## 5. Messages d'état
- loading : requête en cours.
- no_geometry : aucune géométrie acceptée n'est disponible.
- no_data : aucune série temporelle de secteurs n'est publiée.
- error : échec de la requête.
- demonstration : contenu synthétique marqué EXEMPLE – NON RÉEL.
- offline : absence de réseau ; afficher l'âge de tout snapshot en cache.
- /ready indique l'état de préparation de la persistance, pas la disponibilité opérationnelle de la station.

## 6. Exporter
Les exports GeoJSON et PNG doivent conserver l'attribution, la licence, la date de collecte, le hash et l'avertissement. Ne pas exporter une image sans métadonnées de provenance. Une collection vide doit rester vide ; ne pas ajouter de géométrie de remplissage.

## 7. Protocole pilote en mode observation parallèle pour le personnel
1. Définir par écrit les secteurs, les responsables et la période du pilote.
2. Convenir des mesures indépendantes partageables, avec unités, instrument, heure UTC et localisation.
3. Enregistrer la source et l'incertitude de chaque mesure.
4. Maintenir le système en mode observation parallèle ; ne pas modifier les procédures d'exploitation.
5. Comparer les sorties aux observations indépendantes et consigner les écarts.
6. Marquer comme absente toute source insuffisamment traçable.
7. Clore la période par un rapport de couverture, limites et données manquantes.

## 8. Guide opérateur
Démonstration locale en une commande : scripts/demo.sh. Le mode synthétique est sélectionné avec DATA_MODE=demo et ne représente pas des observations réelles. Vérifier GET /health et GET /ready. Ce dernier indique uniquement l'état de préparation de la persistance. Les changements de schéma passent par le flux de migration, pas par les requêtes utilisateur. Ne pas effectuer de tests d'écriture en production.

## 9. FAQ acheteur technique (15 questions)
1. **Que couvre le produit ?** Un visualiseur expérimental et des contrats API pour les couches de preuve et les sorties de criblage ; ce n'est pas un système officiel d'exploitation.
2. **Quelles stations sont concernées ?** Formigal et Panticosa sont traitées comme des domaines séparés.
3. **Les géométries des pistes sont-elles disponibles ?** L'API renvoie une collection vide tant qu'un jeu de données approuvé et traçable n'existe pas.
4. **Quelle est la source des géométries ?** La provenance doit être déclarée pour chaque entité ; OSM exige attribution et conformité ODbL.
5. **La géométrie OSM est-elle une cartographie officielle de la station ?** Non. C'est une cartographie communautaire qui doit être identifiée comme telle.
6. **Que signifie positional_accuracy_m ?** Une incertitude positionnelle documentée ; elle ne doit pas être déduite de la résolution cartographique.
7. **Les images satellite mesurent-elles l'épaisseur de neige ?** Pas sans étalonnage indépendant et méthode documentée.
8. **Une trace GPS établit-elle les conditions d'une piste ?** Non. Elle décrit le déplacement et la localisation, pas les conditions nivologiques.
9. **Une mesure sectorielle représente-t-elle chaque piste ?** Non. Sa portée spatiale doit être conservée.
10. **Que signifie un horizon 24h ou 7d ?** Une fenêtre temporelle du contrat de sortie ; cela n'implique pas une série horaire complète.
11. **Les couleurs sont-elles des instructions ?** Non. Elles représentent des catégories ou des sorties de modèle.
12. **Que signale /ready ?** Si la persistance est prête pour les opérations qui en dépendent.
13. **Que signifie HTTP 503 ?** L'opération demandée ne peut pas continuer dans l'état actuel ; examiner le détail technique sans supposer une cause non indiquée.
14. **Le système fonctionne-t-il hors ligne ?** La PWA peut conserver le shell et des réponses API en cache ; elle doit afficher l'âge du snapshot. Les tuiles restent indisponibles avant l'empaquetage d'un PMTiles local.
15. **Comment les données sont-elles contrôlées ?** Par la provenance, la licence, la date de capture, le hash, les contrôles qualité et une comparaison indépendante documentée.

## 10. Glossaire
- MODELADO : sortie calculée par une règle ou un modèle.
- SATELITE : produit de capteur orbital avec produit, date, bandes et masques identifiés.
- MEDIDA_ESTACION_PUBLICA : mesure publiée par un opérateur ou une source publique identifiée.
- MEDIDA_ESTACION_CLIENTE : mesure fournie par la station cliente avec protocole et responsable.
- OSM : donnée communautaire OpenStreetMap soumise à ODbL.
- FIXTURE : donnée synthétique de test, non réelle.
- Mode observation parallèle : exécution parallèle sans intervention dans l'exploitation.
- Snapshot : capture immuable des entrées et de leur provenance.

## 11. API et OpenAPI
OpenAPI est généré depuis l'application FastAPI dans CI. Endpoints cartographiques :
- GET /api/v1/map/config
- GET /api/v1/map/pistes?resort=formigal|panticosa
- GET /api/v1/map/sectors?horizon=24h|48h|72h|7d|14d

Les réponses de géométrie et de secteurs utilisent GeoJSON FeatureCollection. Consulter /openapi.json pour le schéma généré par la version déployée.
