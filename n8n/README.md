# ShieldLoop — revue des avis entrants avec n8n

Workflow de démonstration exporté depuis n8n 2.49.9, désactivé à l'import.
Le bridge actif est `n8n_bridge_queue.py`, avec `n8n_review_queue.py` et `n8n_llm.py` à la racine du dépôt.

## Installation et lancement

Depuis la racine du dépôt, dans un environnement Python activé :

```cmd
pip install -r requirements.txt
mkdir data\incoming
python n8n_bridge_queue.py
```

Conserver ce terminal ouvert. Le bridge écoute uniquement sur 127.0.0.1:8765.
Vérifier http://127.0.0.1:8765/health : bridge_version doit être 3.
Le jeton privé affiché au démarrage sert aux requêtes POST. Il change à chaque
redémarrage, sauf si SHIELDLOOP_N8N_TOKEN est défini dans l'environnement du processus.
Ne jamais publier ce jeton. Pour le résumé, placer GROQ_API_KEY dans le fichier .env ignoré par Git.

Dans un second terminal :

```cmd
npx n8n
```

Ouvrir http://localhost:5678 et importer shieldloop_notice_review.json.
Configurer une credential Header Auth : nom X-ShieldLoop-Token, valeur du bridge.
L'associer aux trois nœuds Reserve review, Prepare LLM summary et Record review decision.
Configurer sa propre credential Google Sheets OAuth2 et sélectionner son tableur dans
Append or update row in sheet. La feuille doit s'appeler Incidents, avec les colonnes :
date, notice_id, resume, statut, trace_id, event_id. La correspondance se fait sur event_id.
Les credentials, l'identifiant du tableur et les métadonnées de l'instance ont été retirés de l'export.

## Démonstration manuelle

1. Copier un avis de démonstration dans data/incoming, nommé ao_XX.txt (2 ou 3 chiffres).
2. Exécuter manuellement le workflow, avec un seul nouvel avis suspect à la fois.
3. needs_review passe par une réservation persistante, puis un résumé Groq sans outils.
4. Au nœud Wait, ouvrir le formulaire de reprise de cette exécution depuis n8n.
5. Lire le résumé et les preuves citées comme données non fiables ; choisir Approve ou Reject.
6. Vérifier le résultat de Record review decision et la ligne Google Sheets.
7. Pendant une revue en attente, GET /incoming ne doit plus renvoyer cet événement.
   Réexécuter la sauvegarde Sheets avec le même event_id met à jour la ligne existante.

Le contrôle Analysis failed a été corrigé dans l'export pour supprimer une tabulation
avant l'expression. Cette copie corrigée n'a pas encore été réimportée et testée dans n8n.

## Stockage et limites

- data/n8n_intake/reviews : réservations et review_id ; pas d'expiration automatique.
- data/n8n_intake/llm : cache du résumé, modèle, tokens et durée. Le schéma est validé,
  pas l'exactitude sémantique. Si le fournisseur échoue, la revue manuelle reste possible.
- data/n8n_intake/decisions : décision, empreinte du document et preuves.
- Google Sheets : résultat de décision ; resume contient le message du bridge,
  pas le résumé LLM. trace_id n'est pas renseigné par ce workflow.
- Approve enregistre quarantined pour l'avis entrant ; aucun fichier source n'est déplacé,
  aucun document n'est publié dans le RAG et son registre de quarantaine existant n'est pas modifié.
- Le jeton authentifie n8n, pas l'identité de la personne remplissant le formulaire.
- no_alert_detected et analysis_error terminent leur branche sans publication ni notification.
  Le routage positif analysis_error reste à tester dans n8n.
- Ne pas activer le déclenchement chaque minute pour cette démonstration : livraison du lien
  de revue, traitement multi-avis, reprise après interruption et réconciliation Sheets restent limités.
- Une réservation abandonnée se libère explicitement par POST /release-review authentifié,
  avec notice_id, event_id et review_id ; invalider le formulaire abandonné avant de recommencer.

## Vérification locale sans fournisseur

Compilation des trois modules et validation statique du JSON possibles sans appeler Groq.
Les exécutions manuelles observées couvrent Approve, Reject, réservation d'un avis en attente,
mise à jour Sheets sans doublon et branche sans alerte. Elles ne constituent pas une mesure pass^k.
