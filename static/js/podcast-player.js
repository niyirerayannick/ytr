(function () {
  "use strict";
  document.querySelectorAll(".ytr-audio-player").forEach(function (player) {
    var audio = player.querySelector("audio");
    var toggle = player.querySelector(".ytr-audio-toggle");
    var seek = player.querySelector(".ytr-audio-seek");
    var time = player.querySelector(".ytr-audio-time");
    var speed = player.querySelector(".ytr-audio-speed");
    var save = player.querySelector(".ytr-audio-save");
    var share = player.querySelector(".ytr-audio-share");
    var key = "ytr_audio_" + player.dataset.audioId;

    function format(seconds) {
      if (!isFinite(seconds)) return "0:00";
      var whole = Math.max(0, Math.floor(seconds));
      return Math.floor(whole / 60) + ":" + String(whole % 60).padStart(2, "0");
    }

    toggle.addEventListener("click", function () {
      if (audio.paused) audio.play(); else audio.pause();
    });
    audio.addEventListener("play", function () {
      toggle.textContent = "Pause";
      toggle.setAttribute("aria-label", "Pause");
    });
    audio.addEventListener("pause", function () {
      toggle.textContent = "Play";
      toggle.setAttribute("aria-label", "Play");
    });
    audio.addEventListener("loadedmetadata", function () {
      time.textContent = format(audio.currentTime) + " / " + format(audio.duration);
    });
    audio.addEventListener("timeupdate", function () {
      if (audio.duration) seek.value = String((audio.currentTime / audio.duration) * 100);
      time.textContent = format(audio.currentTime) + " / " + format(audio.duration);
      try { localStorage.setItem(key, String(audio.currentTime)); } catch (e) {}
    });
    seek.addEventListener("input", function () {
      if (audio.duration) audio.currentTime = (parseFloat(seek.value) / 100) * audio.duration;
    });
    speed.addEventListener("change", function () {
      audio.playbackRate = parseFloat(speed.value);
    });
    save.addEventListener("click", function () {
      var savedKey = "ytr_saved_audio";
      try {
        var saved = JSON.parse(localStorage.getItem(savedKey) || "[]");
        var id = player.dataset.audioId;
        if (!saved.includes(id)) saved.push(id);
        localStorage.setItem(savedKey, JSON.stringify(saved));
        save.textContent = "Saved";
      } catch (e) {}
    });
    share.addEventListener("click", function () {
      var source = player.querySelector("source");
      var url = source ? new URL(source.src, window.location.href).href : window.location.href;
      var data = { title: player.dataset.audioTitle, url: url };
      if (navigator.share) navigator.share(data).catch(function () {});
      else if (navigator.clipboard) navigator.clipboard.writeText(url);
    });
    try {
      var resume = parseFloat(localStorage.getItem(key));
      if (resume > 0) audio.addEventListener("loadedmetadata", function () {
        if (resume < audio.duration) audio.currentTime = resume;
      }, { once: true });
    } catch (e) {}
  });
})();
