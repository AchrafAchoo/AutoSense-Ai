<!-- doc_id: SYN-006 -->

# Approbation d'un ordre de travail / Work order approval

> **SIMULATION / FICTION** — Procédure interne fictive AutoSense Pro. / Fictional internal AutoSense Pro procedure.

## Français

La création ou l'envoi d'un ordre de travail est une action sensible. Elle est réservée à un gestionnaire authentifié et exige une approbation explicite du contenu exact avant toute création.

- Présenter au gestionnaire le véhicule, le garage destinataire, le titre et la description.
- Le gestionnaire vérifie le contenu et confirme ou refuse ; aucune approbation ne peut être présumée à partir d'une conversation.
- Le jeton d'approbation est lié au contenu et à l'utilisateur, et doit expirer. Ne jamais réutiliser un jeton pour un contenu modifié.
- Chaque demande porte une clé d'idempotence afin d'éviter les doublons.
- Le destinataire doit être un garage partenaire enregistré. L'envoi demeure simulé dans ce prototype.

Ne jamais placer de jetons, secrets, données d'identification ou vraies informations client dans les documents du corpus.

## English

Creating or sending a work order is a sensitive action. It is restricted to an authenticated manager and requires explicit approval of the exact content before creation.

- Show the manager the vehicle, destination garage, title and description.
- The manager reviews the content and approves or rejects it; approval must never be inferred from a conversation.
- The approval token is bound to the content and user and must expire. Never reuse a token for changed content.
- Each request carries an idempotency key to prevent duplicates.
- The recipient must be a registered partner garage. Sending remains simulated in this prototype.

Never put tokens, secrets, credentials or real customer information in corpus documents.
