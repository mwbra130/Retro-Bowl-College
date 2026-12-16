import importlib.util,os,unittest
os.environ.setdefault("GITHUB_REPOSITORY","owner/repo")
os.environ.setdefault("GITHUB_TOKEN","test")
os.environ.setdefault("GITHUB_EVENT_PATH","/dev/null")
s=importlib.util.spec_from_file_location("bot",".github/scripts/issue_bot.py")
b=importlib.util.module_from_spec(s);s.loader.exec_module(b)
def body(**x):return "\n".join("### "+k+"\n\n"+v for k,v in x.items())
class Tests(unittest.TestCase):
 def test_required_fields(self):self.assertIn("App version installed",b.missing(""))
 def test_feature_fields_are_separate(self):
  absent=b.missing("",b.FEATURE_FIELDS)
  self.assertEqual(absent,["App name","Android package name","Feature requested","Why is this useful?"])
 def test_feature_does_not_require_bug_diagnostics(self):
  body_text=body(**{"App name":"Maps","Android package name":"com.google.android.apps.maps","Feature requested":"Add option","Why is this useful?":"Customization"})
  self.assertEqual(b.missing(body_text,b.FEATURE_FIELDS),[])
  self.assertIn("App version installed",b.missing(body_text))
 def test_logs_optional(self):self.assertNotIn("Error logs",b.missing(""))
 def test_source_requires_url(self):self.assertIn("A direct URL to the APK source",b.missing(body(**{"APK download source and direct link":"APKMirror"})))
 def test_evidence_requires_attachment(self):self.assertIn("A GitHub screenshot/video attachment URL",b.missing(body(**{"Screenshot or screen recording (required)":"see attached"})))
 def test_attachment_link(self):self.assertNotIn("A GitHub screenshot/video attachment URL",b.missing(body(**{"Screenshot or screen recording (required)":"https://github.com/user-attachments/assets/test"})))
if __name__=="__main__":unittest.main()
