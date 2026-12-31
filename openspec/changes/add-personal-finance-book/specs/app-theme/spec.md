## ADDED Requirements

### Requirement: 三套配色主题
系统 MUST 提供三套主题配色，取自 `personalbook-styles.html`：清爽蓝绿（teal，默认）、暖调米白（cream）、深色（dark）；每套主题定义背景、顶部栏、卡片、文字、主色、收入色、支出色、边框色等 CSS 变量，覆盖所有页面。

#### Scenario: 切换为深色主题
- **WHEN** 用户在设置页选择「深色模式」
- **THEN** 全站页面立即应用深色配色，刷新后仍保持深色

#### Scenario: 默认主题
- **WHEN** 用户首次访问应用且浏览器没有保存过主题
- **THEN** 应用使用「清爽蓝绿」主题

### Requirement: 手动切换与本地持久化
主题 SHALL 仅由用户手动在设置页三选一切换，MUST NOT 自动跟随系统深色模式；所选主题 MUST 持久化在浏览器 localStorage（键 `pb-theme`）中，页面加载 SHOULD 在渲染前读取以避免闪烁。

#### Scenario: 刷新后保持选择
- **WHEN** 用户选择「暖调米白」后刷新页面
- **THEN** 页面以「暖调米白」主题渲染

#### Scenario: 登录页也应用主题
- **WHEN** 用户在未登录状态打开登录页
- **THEN** 登录页使用当前已保存的主题配色

#### Scenario: 不自动跟随系统
- **WHEN** 操作系统处于深色模式且用户未手动选择过主题
- **THEN** 应用仍使用默认「清爽蓝绿」主题
