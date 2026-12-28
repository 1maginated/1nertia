"""What the page does with presets, themes, the flip button and Auto apply."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_backend as tb


class PageTest(unittest.TestCase):
    setUpClass = classmethod(tb.BackendTest.__dict__["setUpClass"].__func__)
    tearDownClass = classmethod(tb.BackendTest.__dict__["tearDownClass"].__func__)
    js, wait = tb.BackendTest.js, tb.BackendTest.wait

    def setUp(self):
        self.js("closeWelcome();setMode('easing');0")
        self.wait("library==='easing' && allPresets.length>5 && allPresets[0].library==='easing'")

    def pick(self, name):
        self.js(f"selectPreset(allPresets.findIndex(p=>p.name==={name!r}));0")

    def name(self):
        return self.js("selIdx<0 ? '' : allPresets[selIdx].name")

    def test_flip_changes_the_curve_in_every_mode_that_offers_it(self):
        for mode in ("easing", "overframe", "elastic", "bounce", "catenary", "pulse", "noise", "resonance", "steps", "labs"):
            changed = self.js(f"(()=>{{setMode({mode!r}); pulseOmega1=7.3; if(mode==='easing'){{h1=[.8,.1];h2=[.6,.9];updateLookup()}}"
                              "const now=()=>lookup.map(v=>v.toFixed(6)).join(); const a=now(); flipAll(); const b=now(); flipAll(); return a!==b && now()===a})()")
            self.assertTrue(changed, mode)
        for mode in ("spring", "???"):
            self.assertEqual(self.js(f"setMode({mode!r}); $('flip-btn').style.display"), "none")

    def test_the_selected_preset_stays_selected_when_the_list_is_sorted(self):
        self.pick("linear")
        before = self.js("allPresets.map(p=>p.name).join()")
        self.js("presetOptsSortAZ();0")
        self.wait(f"allPresets.map(p=>p.name).join() !== {before!r}")
        self.assertEqual(self.name(), "linear")

    def test_a_search_never_leaves_a_hidden_preset_selected(self):
        self.pick("linear")
        self.js("filterPresets('quint');0")
        self.assertEqual(self.name(), "")
        self.js("filterPresets('');0")

    def test_delete_then_undo(self):
        self.pick("linear")
        at, count = self.js("selIdx"), self.js("allPresets.length")
        self.js("deleteSelectedPreset();0")
        self.wait(f"allPresets.length==={count - 1}")
        self.assertEqual(self.name(), "", "Delete again would take the next one")
        self.js("undoDelete();0")
        self.wait(f"allPresets.length==={count} && allPresets[{at}].name==='linear'")

    def test_rename_to_the_same_name_keeps_the_preset(self):
        self.pick("ease")
        count = self.js("allPresets.length")
        self.js("_presetCtxRename(); $('dlg-inp').value='ease'; dlgOK();0")
        tb.spin(400)
        self.assertEqual(self.js("allPresets.length"), count)
        self.assertEqual(self.name(), "ease")

    def test_an_overkeyframe_preset_keeps_its_points(self):
        self.js("setMode('overframe'); okfPoints=[]; addOKFPoint(); addOKFPoint(); okfPoints[0].v=.9; pushState();"
                "saveCurrentPreset(); $('dlg-inp').value='mine'; dlgOK();0")
        self.wait("allPresets.some(p=>p.name==='mine')")
        self.js("okfPoints=[];0")
        self.pick("mine")
        self.assertEqual(self.js("okfPoints.length+' '+okfPoints[0].v"), "2 0.9")

    def test_blend_and_labs_presets_come_back(self):
        self.js("setMode('???'); qqqSlots[0].weight=30; saveCurrentPreset(); $('dlg-inp').value='mix'; dlgOK();0")
        self.wait("library==='???' && allPresets.some(p=>p.name==='mix')")
        self.js("qqqSlots[0].weight=100;0")
        self.pick("mix")
        self.assertEqual(self.js("qqqSlots[0].weight"), 30)

    def test_everything_stays_inside_a_narrow_window(self):
        cut_off = """[...document.querySelectorAll('#titlebar button,#toolbar button,#toolbar .mtoggle,#right-panel button,#bottom-bar button')]
            .filter(e => e.offsetParent && !e.closest('[id$=-menu]') && e.getBoundingClientRect().right > innerWidth)
            .map(e => e.id || e.textContent.trim()).join()"""
        modes = "[...document.querySelectorAll('#toolbar [data-mode]')].filter(e=>getComputedStyle(e).display!=='none').map(e=>e.dataset.mode)"
        every = self.js(modes)
        self.addCleanup(self.win.resize, 940, 580)
        for language in ("en", "es", "hi"):
            self.js(f"applyLanguage({language!r});closeWelcome();0")
            for width in (940, 666, 571, 460, 200):
                self.win.resize(width, 560)
                tb.spin(250)
                self.js("$('comp-label').textContent='Fusion Composition 1';0")
                tb.spin(50)
                self.assertEqual(self.js(cut_off), "", (language, width))
                self.assertEqual(sorted(self.js(modes)), sorted(every), (language, width))
        self.assertGreaterEqual(self.win.width(), 460)
        self.js("setMode('bounce');0")
        self.assertTrue(self.js("$('btn-extras-mode').classList.contains('active')"), "bounce is in the menu now")
        self.js("applyLanguage('en');closeWelcome();0")

    def test_the_default_look_comes_back_after_a_theme(self):
        look = "[JSON.stringify(MODE_COLORS),GRID_COLOR,EDGE_COLOR,_readCSSColor('--base'),!!CURVE,document.documentElement.className].join()"
        ours = self.js(look)
        self.js("applySelectedTheme('Nord-MFlow');0")
        self.wait("_activeTheme!==''")
        self.assertNotEqual(self.js(look), ours)
        self.js("applySelectedTheme('');0")
        self.assertEqual(self.js(look), ours)

    def test_cancel_puts_the_colors_back(self):
        look = "[JSON.stringify(MODE_COLORS),JSON.stringify(_CSS_DEFAULTS),GRID_COLOR].join()"
        ours = self.js(look)
        self.js("openSettings(); liveVar('--hl-low','#123456'); liveColor('easing','#00ff00'); cancelSettings();0")
        self.assertEqual(self.js(look), ours)

    def test_auto_apply_only_follows_an_edit(self):
        done = []
        self.win._backend.apply_done.connect(lambda ok, msg: done.append(msg))
        self.js("_sendState(); applyAA(true);0")
        self.js("setMode(mode); applySettingsUI({..._currentSettings, auto_apply:true, welcome_seen:true});0")
        tb.spin(900)
        self.assertEqual(done, [], "wrote to the comp although no curve was edited")
        self.js("h1=[.33,.1]; pushState();0")
        tb.spin(1500)
        self.assertEqual(len(done), 1)
        self.js("applyAA(false);0")

    def test_every_preset_file_draws_and_loads(self):
        for lib in ("easing", "spring", "elastic", "overframe", "bounce", "catenary", "pulse", "noise", "resonance", "steps"):
            self.js(f"setLibrary({lib!r});0")
            self.wait(f"allPresets.length && allPresets.every(p=>(p.library||'easing')==={lib!r})")
            bad = self.js("allPresets.filter((p,i)=>{selectPreset(i); return ![..._presetSamples(p),...lookup].every(isFinite)}).map(p=>p.name).join()")
            self.assertEqual(bad, "", lib)


if __name__ == "__main__":
    unittest.main()
