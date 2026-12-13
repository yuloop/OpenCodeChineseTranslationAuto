package cmd

import (
	"fmt"

	"opencode-cli/internal/core"

	"github.com/spf13/cobra"
)

var deployCmd = &cobra.Command{
	Use:   "deploy",
	Short: "部署命令已退役，请使用 V2 安装器",
	Run: func(cmd *cobra.Command, args []string) {
		runDeploy(false)
	},
}

func init() {
	rootCmd.AddCommand(deployCmd)
}

// runDeploy 只保留旧命令入口；V1 管理工具退役后不再自行复制或清理二进制。
func runDeploy(createShortcut bool) {
	fmt.Println("V1 部署命令已退役；请使用 V2 安装器，避免覆盖正式版或 dev 日更版：")
	fmt.Println("  Linux:   curl -fsSL https://raw.githubusercontent.com/" + core.ReleaseRepository() + "/main/install.sh | bash")
	fmt.Println("  Windows: irm https://raw.githubusercontent.com/" + core.ReleaseRepository() + "/main/install.ps1 | iex")
	fmt.Println("  Linux dev 日更版在上述命令后追加 -s -- --preview；Windows 日更版使用 install-preview.ps1。")
	fmt.Println("源码构建产物可通过 opencode-cli build --deploy=false 生成，但不会自动部署。")
}
