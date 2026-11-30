# NORDOI APP-056 — Preuves portables d'admission exclusive des archives
Candidat de recherche, 30 novembre 2026. Parent exact APP-055 b1a80630990774656ac9db7e8e7e9b279afea657, PR #208, C20 22/22 SUCCESS, 5144 tests, 32 assertions.
Décision : https://github.com/eddarsglobal/nordoi/pull/208#issuecomment-7272013540

Réemploi du protocole APP-046 et de l'audit APP-055. Paquet JSON canonique déterministe, limite 40 Mio, sept membres exactement : archive.json (limite 24 Mio APP-053), statement.json, statement.sig, sender.pub, CHALLENGE.json, START.json, COMPLETE.json. Base64 canonique, limites individuelles héritées, empreintes externes du paquet et du reçu obligatoires, contexte externe complet APP-054 incluant journal, plan, genèse, tête, nonce et clé. Capture bornée, audit authentique du registre source, rejeu du paquet dans un dossier temporaire et relecture des sources avant publication exclusive. Vérification hors ligne après déplacement de toutes les entrées. Refus des chemins arbitraires, données manquantes, Base64 invalide, JSON non canonique, empreintes incorrectes, reçus et signatures altérés. Fixtures APP-056 séparées des anciennes.

Périmètre : les marqueurs reconstruits sont des preuves temporaires et non un registre d'admission vivant; aucune consommation, réinitialisation ni libération de nonce. Le reçu doit être épinglé via une source de confiance externe; aucune preuve indépendante d'admission historique, garde indépendante de clés, anti-rejeu distribué, antirollback global, fraîcheur ou attestation du rejeu vivant. Paquet non signé et non chiffré; la déclaration d'archive embarquée reste authentifiée par APP-054. Aucune autorité d'exécution, admission native, production ou fusion. Sources historiques et RoadMap centrale inchangées.

Gate : 12 nouveaux tests et 1286 régressions par OS, 1298 par OS, 5192 attendus et 32 assertions. 58 suites. Budget CI 330 minutes Windows et 180 autres. Contrôles machine déterministes des neuf fonctions du Bureau, non indépendants.
APP056_FORMAL_BUREAU_CERTIFICATION=NOT_CERTIFIED
R6F=IN_PROGRESS_UNCERTIFIED
R6G=LOCKED_BY_SEQUENCE
NATIVE_ADMISSION_GATES=12_UNMET
PRODUCTION=NOT_AUTHORIZED
MERGE=NONE
PR=DRAFT
