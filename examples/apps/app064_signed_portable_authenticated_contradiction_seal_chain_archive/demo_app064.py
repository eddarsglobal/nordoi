"""Real SSHSIG Ed25519 signature over portable exclusive chain evidence."""
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
from test_app064 import Signed

def main(proof):
    t=Signed("test_01_real_signed_archive")
    t.setUp()
    try:
        t.complete()
        paths=[t.t.output,t.message,t.sig,t.public]
        before={p:p.read_bytes() for p in paths}
        verified=t.verify()
        t.t.t.root.rename(t.base/"detached-registry")
        t.t.t.file.rename(t.base/"detached-plan")
        t.t.t.t.t.journal.rename(t.base/"detached-journal")
        detached=t.verify()
        blocked=False
        try:
            t.verify(receiver="wrong-recipient")
        except Exception:
            blocked=True
        t.sign(namespace="nordoi-transfer@eddarsglobal")
        wrong_namespace=False
        try:
            t.verify()
        except Exception:
            wrong_namespace=True
        finally:
            t.sig.write_bytes(before[t.sig])
        checks=[
          ("REAL_SIGNATURE_VERIFIED",verified["crypto_signature"]=="SSHSIG_ED25519_VERIFIED"),
          ("EXACT_ARCHIVE_BOUND",verified["archive_sha256"]==t.archive["archive_sha256"]),
          ("EXACT_HEAD_BOUND",verified["head_sha256"]==t.t.t.head),
          ("DETACHED_REPLAY",detached==verified),
          ("WRONG_RECIPIENT_BLOCKED",blocked),
          ("WRONG_NAMESPACE_BLOCKED",wrong_namespace),
          ("SOURCE_PRESERVED_NO_OVERCLAIM",{p:p.read_bytes() for p in paths}==before and verified["historical_live_replay"]=="NOT_ATTESTED" and verified["independent_key_custody"]=="NOT_PROVEN"),
          ("NO_EXECUTION_AUTHORITY",not verified["execution_authorized"] and not verified["reservation_release_authorized"] and not verified["nonce_reset_authorized"])]
        claims=[]
        for name,ok in checks:
            assert ok,name
            claims.append("APP064_"+name+"=PASS")
        assert len(claims)==8
        proof.mkdir(parents=True,exist_ok=True)
        (proof/"APP064_DEMO.json").write_text(json.dumps({"assertions":claims,"verified":verified},indent=2)+"\n",encoding="utf-8")
        for claim in claims: print(claim)
    finally:
        t.doCleanups()

if __name__=="__main__":
    main(Path(sys.argv[1]))
