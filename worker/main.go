// Command worker serves the bakery's daily bake sheet.
//
// The sheet is read from a YAML config file. Callers (the scheduler that
// prints the sheet each morning) must send a JWT signed with the HS256 key
// stored in key_file.
package main

import (
	"bytes"
	"errors"
	"flag"
	"fmt"
	"log"
	"net/http"
	"os"
	"strings"
	"time"

	"github.com/golang-jwt/jwt/v4"
	"golang.org/x/text/cases"
	"golang.org/x/text/language"
	"gopkg.in/yaml.v2"
)

// Config is the worker's YAML configuration.
type Config struct {
	Listen   string     `yaml:"listen"`
	Bakery   string     `yaml:"bakery"`
	Issuer   string     `yaml:"issuer"`
	KeyFile  string     `yaml:"key_file"`
	Products []BakeItem `yaml:"products"`
}

// BakeItem is one line of the bake sheet.
type BakeItem struct {
	Name     string `yaml:"name"`
	Quantity int    `yaml:"quantity"`
}

// SheetClaims are the claims of a bake sheet request token.
type SheetClaims struct {
	Shift string `json:"shift"`
	jwt.RegisteredClaims
}

func loadConfig(path string) (*Config, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	cfg := &Config{Listen: ":8081", Bakery: "Crumb"}
	if err := yaml.Unmarshal(data, cfg); err != nil {
		return nil, fmt.Errorf("parse %s: %w", path, err)
	}
	if cfg.Issuer == "" {
		return nil, fmt.Errorf("%s: issuer is required", path)
	}
	return cfg, nil
}

func verifyToken(raw string, key []byte, issuer string) (*SheetClaims, error) {
	claims := &SheetClaims{}
	token, err := jwt.ParseWithClaims(raw, claims, func(t *jwt.Token) (interface{}, error) {
		if _, ok := t.Method.(*jwt.SigningMethodHMAC); !ok {
			return nil, fmt.Errorf("unexpected signing method %v", t.Header["alg"])
		}
		return key, nil
	})
	if err != nil {
		return nil, err
	}
	if !token.Valid {
		return nil, errors.New("token is not valid")
	}
	if !claims.VerifyIssuer(issuer, true) {
		return nil, fmt.Errorf("unexpected issuer %q", claims.Issuer)
	}
	return claims, nil
}

// titleCase formats product names for the printed sheet, e.g. "cinnamon bun" -> "Cinnamon Bun".
func titleCase(s string) string {
	return cases.Title(language.English).String(strings.TrimSpace(s))
}

func bakeSheetHandler(cfg *Config, key []byte) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		raw := strings.TrimPrefix(r.Header.Get("Authorization"), "Bearer ")
		claims, err := verifyToken(raw, key, cfg.Issuer)
		if err != nil {
			http.Error(w, "unauthorized", http.StatusUnauthorized)
			return
		}
		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
		fmt.Fprintf(w, "%s bake sheet (%s shift)\n", cfg.Bakery, claims.Shift)
		for _, item := range cfg.Products {
			fmt.Fprintf(w, "%-20s %4d\n", titleCase(item.Name), item.Quantity)
		}
	}
}

func main() {
	configPath := flag.String("config", "worker.yaml", "path to the YAML config file")
	flag.Parse()

	cfg, err := loadConfig(*configPath)
	if err != nil {
		log.Fatal(err)
	}
	key, err := os.ReadFile(cfg.KeyFile)
	if err != nil {
		log.Fatalf("read signing key: %v", err)
	}

	mux := http.NewServeMux()
	mux.HandleFunc("/bake-sheet", bakeSheetHandler(cfg, bytes.TrimSpace(key)))
	srv := &http.Server{Addr: cfg.Listen, Handler: mux, ReadHeaderTimeout: 10 * time.Second}
	log.Printf("worker listening on %s", cfg.Listen)
	log.Fatal(srv.ListenAndServe())
}
