/* Features: Enhances the issue tree and refreshes dynamic issue content. */
(function () {
  "use strict";

  const messageList = document.getElementById("message-list");
  const pollList = document.getElementById("poll-list");
  const attachmentReview = document.getElementById("attachment-review");
  const refreshButton = document.getElementById("refresh-messages");
  const treeRoot = document.getElementById("issue-tree");
  const treeSearch = document.getElementById("tree-search");
  let refreshInFlight = false;

  function isNearBottom() {
    if (!messageList) {
      return false;
    }
    const remaining = messageList.scrollHeight
      - messageList.scrollTop
      - messageList.clientHeight;
    return remaining < 90;
  }

  function scrollToLatest() {
    if (messageList) {
      messageList.scrollTop = messageList.scrollHeight;
    }
  }

  function replaceContent(current, next) {
    if (current && next && current.innerHTML !== next.innerHTML) {
      current.innerHTML = next.innerHTML;
    }
  }

  async function refreshDynamicContent(forceScroll) {
    if (!messageList) {
      return;
    }
    // Skip a new cycle while the previous request is still running.
    if (refreshInFlight) {
      return;
    }
    refreshInFlight = true;
    const shouldScroll = forceScroll || isNearBottom();
    try {
      // Bypass browser caches so new records appear on the next cycle.
      const response = await fetch(window.location.href, {
        cache: "no-store",
        headers: {
          "Cache-Control": "no-cache",
          "Pragma": "no-cache",
          "X-Requested-With": "HTML"
        }
      });
      if (!response.ok) {
        return;
      }
      const pageHtml = await response.text();
      const nextDocument = new DOMParser().parseFromString(
        pageHtml,
        "text/html"
      );
      // Update only dynamic sections so open forms keep their values.
      const nextList = nextDocument.getElementById("message-list");
      if (nextList && nextList.innerHTML !== messageList.innerHTML) {
        const hadRequest = Boolean(
          messageList.querySelector(".join-request-card")
        );
        messageList.innerHTML = nextList.innerHTML;
        const hasRequest = Boolean(
          messageList.querySelector(".join-request-card")
        );
        // Keep newly arrived requests visible at the top of the board.
        if (hasRequest && !hadRequest) {
          messageList.scrollTop = 0;
        } else if (shouldScroll) {
          scrollToLatest();
        }
      }
      replaceContent(
        pollList,
        nextDocument.getElementById("poll-list")
      );
      replaceContent(
        attachmentReview,
        nextDocument.getElementById("attachment-review")
      );
    } catch (error) {
      console.error("Refresh failed.", error);
    } finally {
      refreshInFlight = false;
    }
  }

  function treeChildren(node) {
    const container = Array.from(node.children).find(function (child) {
      return child.classList.contains("tree-children");
    });
    if (!container) {
      return [];
    }
    return Array.from(container.children).filter(function (child) {
      return child.classList.contains("tree-node");
    });
  }

  function filterTreeNode(node, query) {
    const title = (node.dataset.issueTitle || "").toLowerCase();
    const ownMatch = title.includes(query);
    let childMatch = false;
    treeChildren(node).forEach(function (child) {
      if (filterTreeNode(child, query)) {
        childMatch = true;
      }
    });
    const visible = !query || ownMatch || childMatch;
    node.hidden = !visible;
    if (query && childMatch) {
      const container = Array.from(node.children).find(function (child) {
        return child.classList.contains("tree-children");
      });
      if (container) {
        container.hidden = false;
      }
      const toggle = node.querySelector(".tree-toggle");
      if (toggle) {
        toggle.setAttribute("aria-expanded", "true");
      }
    }
    return visible;
  }

  document.querySelectorAll(".tree-toggle").forEach(function (toggle) {
    toggle.addEventListener("click", function () {
      const targetId = toggle.getAttribute("aria-controls");
      const target = targetId ? document.getElementById(targetId) : null;
      if (!target) {
        return;
      }
      const willExpand = toggle.getAttribute("aria-expanded") !== "true";
      toggle.setAttribute("aria-expanded", String(willExpand));
      target.hidden = !willExpand;
    });
  });

  if (treeSearch && treeRoot) {
    treeSearch.addEventListener("input", function () {
      const query = treeSearch.value.trim().toLowerCase();
      Array.from(treeRoot.children).forEach(function (node) {
        filterTreeNode(node, query);
      });
    });
  }

  if (messageList && messageList.querySelector(".join-request-card")) {
    messageList.scrollTop = 0;
  } else {
    scrollToLatest();
  }
  if (refreshButton) {
    refreshButton.addEventListener("click", function () {
      refreshDynamicContent(true);
    });
  }
  // Poll current server data every five seconds.
  window.setInterval(function () {
    refreshDynamicContent(false);
  }, 5000);
})();
