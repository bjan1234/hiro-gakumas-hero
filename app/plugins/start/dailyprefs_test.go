package start

import (
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/egoist/mygo/ui"

	"github.com/matto49/hiro-gakumas-hero/app/plugins/plugintest"
)

// 11-27 用户：日常页的选项（竞赛打哪个、商店买什么…）不保存，每次打开都回到缺省。
func TestDailyOptionsRemembered(t *testing.T) {
	home := t.TempDir()
	h := plugintest.New(map[string]string{})
	h.HomeDir = home
	s := &state{}
	tt := ui.NewTester(func(c *ui.Context) { s.dailyOptions(c, h) }, 700, 900)
	tt.Frame()
	if _, err := os.Stat(filepath.Join(home, "daily-prefs.json")); err == nil {
		t.Fatal("没改选项就不该写文件")
	}
	s.contestPick, s.shopMode, s.shopItems, s.shopRefresh = 2, 1, "再挑战券", true
	s.shopAP[2], s.gachaMode, s.gachaN[0] = true, 2, "3"
	tt.Frame()
	if _, err := os.Stat(filepath.Join(home, "daily-prefs.json")); err != nil {
		t.Fatalf("改了没存：%v", err)
	}

	// 重新打开（新的 state）：首页的「领日常奖励」不开日常页也按存的选项发起
	s2 := &state{}
	got := strings.Join(s2.dailyArgv(h), " ")
	for _, want := range []string{"--contest-pick 2", "--shop recommended", "--shop-refresh on", "--shop-items 再挑战券", "--shop-ap retry", "--coin-gacha friend:3"} {
		if !strings.Contains(got, want) {
			t.Errorf("读回来的参数没有 %q：%q", want, got)
		}
	}
}

func TestDailyPrefsBadValuesFallBack(t *testing.T) {
	home := t.TempDir()
	_ = os.WriteFile(filepath.Join(home, "daily-prefs.json"), []byte(`{"contest_pick":9,"shop_mode":-1,"gacha_mode":5}`), 0o644)
	h := plugintest.New(map[string]string{})
	h.HomeDir = home
	s := &state{}
	got := strings.Join(s.dailyArgv(h), " ")
	if strings.Contains(got, "--contest-pick") || !strings.Contains(got, "--shop off") || !strings.Contains(got, "--coin-gacha off") {
		t.Errorf("写错的值要照缺省：%q", got)
	}
}

// CodeRabbit #217：写不成时记下原因（日常页显示），存上了清掉。
func TestDailyPrefsSaveErrorShown(t *testing.T) {
	home := t.TempDir()
	if err := os.Mkdir(filepath.Join(home, "daily-prefs.json"), 0o755); err != nil { // 同名目录：写文件一定失败
		t.Fatal(err)
	}
	h := plugintest.New(map[string]string{})
	h.HomeDir = home
	s := &state{}
	tt := ui.NewTester(func(c *ui.Context) { s.dailyOptions(c, h) }, 700, 900)
	tt.Frame()
	s.contestPick = 2
	tt.Frame()
	if s.dailyErr == "" {
		t.Fatal("没存上要记原因")
	}
	_ = os.Remove(filepath.Join(home, "daily-prefs.json"))
	tt.Frame()
	if s.dailyErr != "" {
		t.Fatalf("存上了要清掉：%q", s.dailyErr)
	}
}
