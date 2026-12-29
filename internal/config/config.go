package config

import (
	"fmt"
	"net"
	"os"
	"strconv"
	"strings"
)

type Config struct {
	Iface     string
	TargetIP  string
	Firmware  string
	PS5MAC    net.HardwareAddr
	PS5LL     string
	Payload   string
	ELFLdrPort int
	RetryDelay float64
	KASLRSettle int
	PayloadDelay float64
	AutoloaderPath string
	ExploitPath string
	WebUIEnabled bool
	WebUIPort  int
	WebUIHost  string
	AutoStart  bool
	DataDir    string
}

func env(name, fallback string) string {
	v := os.Getenv(name)
	if v == "" {
		return fallback
	}
	return v
}

func envBool(name string) bool {
	v := strings.ToLower(os.Getenv(name))
	return v == "1" || v == "true" || v == "yes"
}

func Load() (*Config, error) {
	c := &Config{
		Iface:          env("IFACE", "eth0"),
		TargetIP:       env("TARGET_IP", "10.77.0.2"),
		Firmware:       env("FIRMWARE", "13.00"),
		Payload:        env("PAYLOAD", "relapse"),
		ELFLdrPort:     9021,
		RetryDelay:     2.0,
		AutoloaderPath: env("AUTOLOADER", "/app/autoloader.elf"),
		ExploitPath:    env("EXPLOIT_PATH", "/app/ps5-blu-point/exploit.py"),
		WebUIEnabled:   envBool("WEBUI_ENABLED"),
		WebUIPort:      9055,
		WebUIHost:      env("WEBUI_HOST", "0.0.0.0"),
		AutoStart:      envBool("WEBUI_AUTO_START") || envBool("AUTO_START"),
		DataDir:        env("DATA_DIR", "/data"),
	}

	if v := os.Getenv("ELFLDR_PORT"); v != "" {
		p, err := strconv.Atoi(v)
		if err != nil {
			return nil, fmt.Errorf("invalid ELFLDR_PORT: %s", v)
		}
		c.ELFLdrPort = p
	}

	if v := os.Getenv("WEBUI_PORT"); v != "" {
		p, err := strconv.Atoi(v)
		if err != nil {
			return nil, fmt.Errorf("invalid WEBUI_PORT: %s", v)
		}
		c.WebUIPort = p
	}

	if v := os.Getenv("RETRY_DELAY"); v != "" {
		f, err := strconv.ParseFloat(v, 64)
		if err != nil {
			return nil, fmt.Errorf("invalid RETRY_DELAY: %s", v)
		}
		c.RetryDelay = f
	}

	if v := os.Getenv("PAYLOAD_DELAY"); v != "" {
		f, err := strconv.ParseFloat(v, 64)
		if err != nil {
			return nil, fmt.Errorf("invalid PAYLOAD_DELAY: %s", v)
		}
		c.PayloadDelay = f
	}

	if v := os.Getenv("KASLR_SETTLE_US"); v != "" {
		i, err := strconv.Atoi(v)
		if err != nil {
			return nil, fmt.Errorf("invalid KASLR_SETTLE_US: %s", v)
		}
		c.KASLRSettle = i
	}

	if v := os.Getenv("PS5_MAC"); v != "" {
		mac, err := net.ParseMAC(v)
		if err != nil {
			return nil, fmt.Errorf("invalid PS5_MAC: %s", v)
		}
		c.PS5MAC = mac
		if os.Getenv("PS5_LL") == "" {
			c.PS5LL = macToLinkLocal(mac)
		}
	}

	if v := os.Getenv("PS5_LL"); v != "" {
		c.PS5LL = v
	}

	return c, nil
}

func macToLinkLocal(mac net.HardwareAddr) string {
	if len(mac) != 6 {
		return ""
	}
	b := make([]byte, 6)
	copy(b, mac)
	b[0] ^= 0x02
	return fmt.Sprintf("fe80::%02x%02x:%02xff:fe%02x:%02x%02x",
		b[0], b[1], b[2], b[3], b[4], b[5])
}
