Test de régression : clé API perdue pour un acheteur existant

Date : 2026-12-13

Source : test utilisateur sur docs/runbook.md.

Exemple de question utilisée

Question en anglais :

« I lost my API key. Which command replaces it? »

Comportement correct attendu

Pour l’acheteur de test existant test_agent, la réponse doit citer le
runbook et contenir la commande complète :

uv run python -m scripts.rotate_test_key


Résultat observé avant la correction

• FOUND: True.
• La réponse citée vient de runbook-0000.
• La réponse expliquait comment démarrer l’API au lieu d’indiquer la
  commande de remplacement de la clé.
• EXPECTED COMMAND PRESENT: False.

La commande attendue se trouvait dans les passages runbook-0000 et
runbook-0001, mais seul runbook-0000 était cité dans la réponse.
Elle apparaissait dans la phrase 8 fournie au sélecteur de phrases
pour runbook-0000.

Analyse

L’ingestion du document a fonctionné et le passage contenant la
réponse a été trouvé.

L’échec est lié à la sélection de la phrase dans rag/answerer.py :
les phrases choisies parlaient de démarrer l’API plutôt que de remplacer
la clé API perdue.

FOUND: True signifie seulement qu’un résultat a été trouvé. Cela ne
garantit pas que le passage final répond à la question.

Action requise

Corriger la sélection des phrases dans rag/answerer.py afin de mieux
choisir les phrases qui répondent aux mots de la question.

Ne pas ajouter une règle en dur valable uniquement pour ce document ou
cette commande.

Test à automatiser

Ajouter le test dans tests/unit/test_answerer.py.

Le test doit :

1. préparer un corpus temporaire contenant docs/runbook.md ;
2. poser exactement la question anglaise ci-dessus ;
3. vérifier que found vaut True ;
4. vérifier que la réponse contient scripts.rotate_test_key ;
5. vérifier qu’au moins une citation provient de runbook.md.

Le test lit et vérifie uniquement le texte de la réponse. Il ne doit
jamais exécuter la commande de rotation, désactiver une clé, modifier
la base ou appeler Groq.

Priorité

Haute : ce test de régression doit réussir avant d’ajouter d’autres
opérations susceptibles de modifier la base de données ou les clés.