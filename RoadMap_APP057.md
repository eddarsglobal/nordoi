# NORDOI APP-057 — Signature des preuves portables d'admission exclusive
Candidat de recherche, 30 novembre 2026. Parent exact APP-056 371ed34a49c65a2045a9dc823d47393f7ad2f32e, PR #209, C20 22/22 SUCCESS, 5192 tests, 32 assertions.
Décision : https://github.com/eddarsglobal/nordoi/pull/209#issuecomment-7281408866

Réemploi du protocole APP-047, de la vérification APP-056 et de l'audit APP-055. Déclaration canonique du destinataire, limitée à 16 Kio, liant le contexte intégral du défi, le paquet, le reçu et l'empreinte externe de la clé publique du destinataire. Préparation non signée seulement après audit du registre local et rejeu détaché du paquet, comparaison du reçu exact et contrôle de stabilité. Publication exclusive. Signature externe SSHSIG Ed25519 sous namespace nordoi-exclusive-admission-ack-v1@eddarsglobal; aucune clé privée acceptée par le moteur. Vérification côté émetteur avec clé publique épinglée, distincte de celle de l'émetteur, rejeu isolé APP-056 et relecture des entrées. Fixtures APP-057 isolées. Refus de la clé de l'émetteur, d'un namespace erroné, des substitutions de contexte et des modifications de reçu ou paquet.

Périmètre : assertion signée du destinataire sous ancrage de confiance externe, pas attestation indépendante de son identité administrative ou de l'admission historique. Aucun état de nonce vivant vérifié, aucune consommation ou protection contre la répétition de l'ACK, aucun antirollback global, fraîcheur temporelle, garde indépendante de clés ou chiffrement du paquet. Aucune autorité d'exécution, libération, réinitialisation, admission native, production ou fusion. Sources historiques et RoadMap centrale inchangées.

Gate : 12 nouveaux tests et 1298 régressions par OS, 1310 par OS, 5240 attendus et 32 assertions. 59 suites. Budget CI 330 minutes Windows et 180 autres. Contrôles machine déterministes des neuf fonctions du Bureau, non indépendants.
APP057_FORMAL_BUREAU_CERTIFICATION=NOT_CERTIFIED
R6F=IN_PROGRESS_UNCERTIFIED
R6G=LOCKED_BY_SEQUENCE
NATIVE_ADMISSION_GATES=12_UNMET
PRODUCTION=NOT_AUTHORIZED
MERGE=NONE
PR=DRAFT
