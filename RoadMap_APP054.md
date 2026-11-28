# NORDOI APP-054 — Moteur de signature des archives portables de chaînes exclusives
Candidat de recherche, 28 novembre 2026. Parent exact APP-053 b9f7e43cec9f1f437294b1de45e8ee88f9bac57c, PR #206, C20 22/22 SUCCESS, 5048 tests, 32 assertions.
Décision : https://github.com/eddarsglobal/nordoi/pull/206#issuecomment-7244823660

Déclaration canonique bornée de 4096 octets liant émetteur, destinataire, nonce, empreinte externe de clé publique Ed25519, archive, plan, journal, genèse et tête. Namespace SSHSIG dédié. Réemploi du contrat APP-044 et du contrôle de clé APP-020; rejeu APP-053 sur octets capturés dans un dossier temporaire. Préparation non signée avec publication exclusive; signature externe (clé privée jamais fournie au moteur). Vérification de la signature via OpenSSH, vérification structurelle de l'archive, relecture des entrées. Douze tests nouveaux, signature réelle en laboratoire, mauvaises clés, namespace, destinataire, nonce, empreintes, altérations, refus d'écrasement et rejeu détaché.

Périmètre : preuve de possession de la clé de signature au moment de la signature et liaison à l'identité déclarée sous empreinte externe de confiance; aucune preuve d'enrôlement d'une identité administrative réelle, garde indépendante, fraîcheur ou consommation de nonce. Aucun chiffrement, antirollback global, exclusivité distribuée ou attestation du rejeu vivant historique. Aucune autorité d'exécution, libération, réinitialisation, production, fusion ou admission native. Sources historiques et RoadMap centrale inchangées.

Gate : 12 nouveaux tests et 1262 régressions par OS, 1274 par OS, 5096 attendus et 32 assertions. 56 suites. Budget CI 330 minutes Windows et 180 autres. Contrôles machine déterministes des neuf fonctions du Bureau, non indépendants.
APP054_FORMAL_BUREAU_CERTIFICATION=NOT_CERTIFIED
R6F=IN_PROGRESS_UNCERTIFIED
R6G=LOCKED_BY_SEQUENCE
NATIVE_ADMISSION_GATES=12_UNMET
PRODUCTION=NOT_AUTHORIZED
MERGE=NONE
PR=DRAFT
