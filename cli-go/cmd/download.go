package cmd

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"io"
	"os"
	"strings"

	"opencode-cli/internal/core"

	"github.com/spf13/cobra"
)

var downloadCmd = &cobra.Command{
	Use:   "download",
	Short: "已退役：显示 V2 安装方式",
	Long:  "The V1 management-tool download is retired; use the V2 install scripts",
	Run: func(cmd *cobra.Command, args []string) {
		runDownload()
	},
}

func init() {
	rootCmd.AddCommand(downloadCmd)
}

// runDownload 保留旧命令入口，但 V1 管理工具已退役，安装统一交给 V2 安装脚本。
func runDownload() {
	fmt.Println("V1 管理工具已退役；请使用 V2 安装脚本直接安装正式版或 dev 日更版：")
	fmt.Println("  Linux:   curl -fsSL https://raw.githubusercontent.com/" + core.ReleaseRepository() + "/main/install.sh | bash")
	fmt.Println("  Windows: irm https://raw.githubusercontent.com/" + core.ReleaseRepository() + "/main/install.ps1 | iex")
	fmt.Println("  Linux dev 日更版: curl -fsSL https://raw.githubusercontent.com/" + core.ReleaseRepository() + "/main/install.sh | bash -s -- --preview")
	fmt.Println("  Windows dev 日更版: powershell -Command \"irm https://raw.githubusercontent.com/" + core.ReleaseRepository() + "/main/install-preview.ps1 | iex\"")
}

func verifyAssetDigest(path, digest string) error {
	const prefix = "sha256:"
	if !strings.HasPrefix(strings.ToLower(digest), prefix) {
		return fmt.Errorf("不支持的摘要格式: %s", digest)
	}

	expected := strings.TrimSpace(digest[len(prefix):])
	if len(expected) != sha256.Size*2 {
		return fmt.Errorf("无效的 SHA-256 摘要长度")
	}

	file, err := os.Open(path)
	if err != nil {
		return err
	}
	defer file.Close()

	hash := sha256.New()
	if _, err := io.Copy(hash, file); err != nil {
		return err
	}
	actual := hex.EncodeToString(hash.Sum(nil))
	if !strings.EqualFold(actual, expected) {
		return fmt.Errorf("SHA-256 不匹配: 期望 %s，实际 %s", expected, actual)
	}
	return nil
}
