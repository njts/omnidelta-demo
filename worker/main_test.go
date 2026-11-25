package main

import (
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
	"time"

	"github.com/golang-jwt/jwt/v4"
)

var testKey = []byte("not-a-real-key")

const testConfig = `listen: ":9090"
bakery: Crumb
issuer: crumb-scheduler
key_file: /run/secrets/worker_jwt_key
products:
  - name: sourdough loaf
    quantity: 40
  - name: " cinnamon bun "
    quantity: 60
`

func writeConfig(t *testing.T, body string) string {
	t.Helper()
	path := filepath.Join(t.TempDir(), "worker.yaml")
	if err := os.WriteFile(path, []byte(body), 0o600); err != nil {
		t.Fatal(err)
	}
	return path
}

func signToken(t *testing.T, method jwt.SigningMethod, key interface{}, issuer string, expires time.Time) string {
	t.Helper()
	claims := SheetClaims{
		Shift: "morning",
		RegisteredClaims: jwt.RegisteredClaims{
			Issuer:    issuer,
			Subject:   "scheduler",
			ExpiresAt: jwt.NewNumericDate(expires),
		},
	}
	raw, err := jwt.NewWithClaims(method, claims).SignedString(key)
	if err != nil {
		t.Fatal(err)
	}
	return raw
}

func TestLoadConfig(t *testing.T) {
	cfg, err := loadConfig(writeConfig(t, testConfig))
	if err != nil {
		t.Fatal(err)
	}
	if cfg.Listen != ":9090" || cfg.Bakery != "Crumb" || cfg.Issuer != "crumb-scheduler" {
		t.Errorf("unexpected config: %+v", cfg)
	}
	if cfg.KeyFile != "/run/secrets/worker_jwt_key" {
		t.Errorf("KeyFile = %q", cfg.KeyFile)
	}
	if len(cfg.Products) != 2 || cfg.Products[1].Quantity != 60 {
		t.Errorf("unexpected products: %+v", cfg.Products)
	}
}

func TestLoadConfigErrors(t *testing.T) {
	bodies := map[string]string{
		"invalid yaml":   "products: [\n",
		"missing issuer": "bakery: Crumb\n",
	}
	for name, body := range bodies {
		t.Run(name, func(t *testing.T) {
			if _, err := loadConfig(writeConfig(t, body)); err == nil {
				t.Fatal("expected an error")
			}
		})
	}
	if _, err := loadConfig(filepath.Join(t.TempDir(), "missing.yaml")); err == nil {
		t.Fatal("expected an error for a missing file")
	}
}

func TestVerifyToken(t *testing.T) {
	future := time.Now().Add(time.Hour)

	claims, err := verifyToken(signToken(t, jwt.SigningMethodHS256, testKey, "crumb-scheduler", future), testKey, "crumb-scheduler")
	if err != nil {
		t.Fatalf("valid token rejected: %v", err)
	}
	if claims.Shift != "morning" || claims.Subject != "scheduler" {
		t.Errorf("unexpected claims: %+v", claims)
	}

	rejected := map[string]string{
		"expired":      signToken(t, jwt.SigningMethodHS256, testKey, "crumb-scheduler", time.Now().Add(-time.Minute)),
		"wrong key":    signToken(t, jwt.SigningMethodHS256, []byte("another-key"), "crumb-scheduler", future),
		"wrong issuer": signToken(t, jwt.SigningMethodHS256, testKey, "someone-else", future),
		"alg none":     signToken(t, jwt.SigningMethodNone, jwt.UnsafeAllowNoneSignatureType, "crumb-scheduler", future),
		"malformed":    "not.a.token",
	}
	for name, raw := range rejected {
		t.Run(name, func(t *testing.T) {
			if _, err := verifyToken(raw, testKey, "crumb-scheduler"); err == nil {
				t.Fatal("expected the token to be rejected")
			}
		})
	}
}

func TestTitleCase(t *testing.T) {
	tests := map[string]string{
		"sourdough loaf":   "Sourdough Loaf",
		"  cinnamon bun ":  "Cinnamon Bun",
		"PAIN AU CHOCOLAT": "Pain Au Chocolat",
	}
	for in, want := range tests {
		if got := titleCase(in); got != want {
			t.Errorf("titleCase(%q) = %q, want %q", in, got, want)
		}
	}
}

func TestBakeSheetHandler(t *testing.T) {
	cfg, err := loadConfig(writeConfig(t, testConfig))
	if err != nil {
		t.Fatal(err)
	}
	handler := bakeSheetHandler(cfg, testKey)

	req := httptest.NewRequest(http.MethodGet, "/bake-sheet", nil)
	req.Header.Set("Authorization", "Bearer "+signToken(t, jwt.SigningMethodHS256, testKey, "crumb-scheduler", time.Now().Add(time.Hour)))
	rec := httptest.NewRecorder()
	handler(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("status = %d, body = %q", rec.Code, rec.Body.String())
	}
	want := "Crumb bake sheet (morning shift)\n" +
		"Sourdough Loaf         40\n" +
		"Cinnamon Bun           60\n"
	if got := rec.Body.String(); got != want {
		t.Errorf("body = %q, want %q", got, want)
	}

	rec = httptest.NewRecorder()
	handler(rec, httptest.NewRequest(http.MethodGet, "/bake-sheet", nil))
	if rec.Code != http.StatusUnauthorized {
		t.Errorf("request without a token: status = %d, want 401", rec.Code)
	}
}
