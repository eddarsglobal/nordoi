# NORDOI APP-055 — Admission exclusive des archives signées
Candidat de recherche, 29 novembre 2026. Parent exact APP-054 FIX1 cacfd2665216fae527f4f3eece5b347a2d2bb613, PR #207, C20 22/22 SUCCESS, 5096 tests, 32 assertions.
Décision : https://github.com/eddarsglobal/nordoi/pull/207#issuecomment-7261795644

Réemploi du protocole d'admission locale APP-045 et de la vérification APP-054. Émission d'un défi aléatoire 256 bits lié aux identités, clé, archive, plan, journal, genèse et tête. Admission après vérification cryptographique et structurelle; création exclusive d'un dossier consumed par nonce; publication START et COMPLETE sans écrasement. Audit en lecture seule avec vérification authentique et comparaison exacte des reçus. Interruption après claim : marqueur conservé, nouvelle admission et audit positif refusés si preuve incomplète. Aucun reset ni reprise automatique. Le registre APP-055 du laboratoire est séparé des anciennes fixtures.

Périmètre : un nonce dans un registre local stable partagé par processus coopérants. Une même archive peut être admise sous un autre défi autorisé et nouvellement signé. Aucun anti-rejeu global, fraîcheur temporelle, durabilité après panne physique, garde indépendante de clés, attestation de rejeu historique vivant ou vérification du journal vivant. Aucun chiffrement, autorité d'exécution, libération, réinitialisation, admission native, production ou fusion. Sources historiques et RoadMap centrale inchangées.

Gate : 12 nouveaux tests et 1274 régressions par OS, 1286 par OS, 5144 attendus et 32 assertions. 57 suites. Budget CI 330 minutes Windows et 180 autres. Contrôles machine déterministes des neuf fonctions du Bureau, non indépendants.
APP055_FORMAL_BUREAU_CERTIFICATION=NOT_CERTIFIED
R6F=IN_PROGRESS_UNCERTIFIED
R6G=LOCKED_BY_SEQUENCE
NATIVE_ADMISSION_GATES=12_UNMET
PRODUCTION=NOT_AUTHORIZED
MERGE=NONE
PR=DRAFT
