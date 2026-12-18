/* 文本富渲染：把内容里的 http(s) 链接变成可点击的 <a>，其余仍安全转义。

## 为什么单独一个文件

三个页面（广场/详情/私聊）都要用，放哪一份脚本里都会造成重复定义或循环引用。
这里挂到 window.RichText，任何页面按需引用。

## 安全边界（重要）

先 esc 转义全部文本，再对「已经转义后的文本」做 URL 识别，把命中的纯 URL
用 <a> 包起来。这样用户输入的 <script>、onerror= 等都被转义成了文本，
不可能注入 HTML —— 链接化只发生在安全转义之后。
*/
(function () {
  // 匹配 http:// 或 https:// 开头的 URL，到空白或中文标点为止
  // 允许 URL 字符 + 常见 URL 符号，但不允许中文标点/全角字符，
  // 否则「http://a.com。结束」会把句号和后面的字一起吞进链接。
  var URL_RE = /(https?:\/\/[A-Za-z0-9\-._~:\/?#@!$&'()*+,;=%]+)/g;

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function rich(text) {
    var safe = esc(text);
    // 已转义的文本里，& 变成了 &amp;，URL 里通常没有 &，直接匹配即可；
    // 链接里的 & 会被 esc 成 &amp;，还原回来再放进 href 属性前再转义一次。
    return safe.replace(URL_RE, function (url) {
      // url 是「已转义后的」文本，若有 &amp; 要还原成 & 再作为 href
      var raw = url.replace(/&amp;/g, "&");
      // 去掉可能粘连的尾部中文标点
      var clean = raw.replace(/[，。！？；：、）】》"']+$/, "");
      var href = esc(clean);
      return '<a href="' + href + '" target="_blank" rel="noopener noreferrer">' +
             esc(clean) + '</a>';
    });
  }

  window.RichText = { rich: rich, esc: esc };
})();
