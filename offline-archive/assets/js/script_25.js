var _____WB$wombat$assign$function_____=function(name){return (self._wb_wombat && self._wb_wombat.local_init && self._wb_wombat.local_init(name))||self[name];};if(!self.__WB_pmw){self.__WB_pmw=function(obj){this.__WB_source=obj;return this;}}{
let window = _____WB$wombat$assign$function_____("window");
let self = _____WB$wombat$assign$function_____("self");
let document = _____WB$wombat$assign$function_____("document");
let location = _____WB$wombat$assign$function_____("location");
let top = _____WB$wombat$assign$function_____("top");
let parent = _____WB$wombat$assign$function_____("parent");
let frames = _____WB$wombat$assign$function_____("frames");
let opens = _____WB$wombat$assign$function_____("opens");
(function ($) {
  $(document).ready(function() {
    var windowsize = $(window).width(),
      contentWidth = $('#content').width();

    var machineName = $("#banner").find('.cta a').attr('class');

    var storage = localStorage.getItem(machineName);

    if (storage != 'closed') {
      $("#banner").css('display', 'block').prepend( "<a class='close'>Close</a>" );
      $(".close").click(function() {
        $('#banner').hide();
        localStorage.setItem(machineName, 'closed');
      });
    }

    if ($('body.drupalorg-site-api').length) {
      var $apiFunctionSignature = $('#api-function-signature'),
        apiFunctionSignatureWidth = $apiFunctionSignature.width();

      if (apiFunctionSignatureWidth > contentWidth || (apiFunctionSignatureWidth < 500 && apiFunctionSignatureWidth === contentWidth)) {
        $apiFunctionSignature.addClass('mobile-table');
      }

      // Use mobile tables for narrow views tables.
      $('table.views-table').each(function() {
        var $this = $(this);
        if ($this.width() < 500 && $this.width() === contentWidth) {
          $this.addClass('mobile-table');
        }
      });
    }
    else {
      $('table').not('#forum table').not('.page-user-track table').not('#project-usage-project-releases').each(function() {
        var $this = $(this);

        if ($this.parents('#drupalorg-issue-credit-form').length) {
          // Do not use mobile tables for Credit & Comitting.
          return;
        }

        if ($this.hasClass('project-issue') && windowsize >= 760) {
          // Do not use mobile tables issue tables on wider screens.
          return;
        }

        // If the table is wider than the width of the window.
        if ($this.width() > windowsize) {
          $this.addClass('mobile-table');
        }
      });
    }

    if ($('body.node-type-guide').length || $('body.node-type-documentation').length) {

      $("#tabs").addClass('js');

      $("#tabs ul li:first-child").prepend( "<span class='toggle'>Toggle</span>" );
      $(".toggle").click(function() {
        $('#tabs').toggleClass('clicked')
      });
    }

    // Main navigation menu accessibility.
    $('#navigation-inner .button > a, #navigation-inner .expanded > a:first-child').focus(function (e) {
      // Delay to reduce double-triggering with click event.
      setTimeout(function () {
        e.target.parentElement.classList.add('menu-expanded');
      }, 100);
    }).click(function (e) {
      e.target.parentElement.classList.toggle('menu-expanded');
      e.preventDefault();
    }).parent().find('a').andSelf().blur(function () {
      // Wait for next element to gain focus.
      setTimeout(function () {
        var trigger = document.querySelector('#navigation-inner .menu-expanded');
        // Check if focused element is still in the expanded menu.
        if (trigger !== null && !trigger.contains(document.activeElement)) {
          trigger.classList.remove('menu-expanded');
        }
      }, 10);
    });

    // Click to expand search.
    $('#search-block-form').submit(function (e) {
      var $header = $(this).parents('#nav-header');
      if (!$header.hasClass('search-expanded')) {
        $header.addClass('search-expanded');
        this.querySelector('input[type="text"]').focus();
        e.preventDefault();
      }
    }).find('input').blur(function () {
      // Wait for next element to gain focus.
      setTimeout(function () {
        var trigger = document.querySelector('#nav-header.search-expanded');
        // Check if focused element is still in the expanded menu.
        if (trigger !== null && !trigger.querySelector('#search-block-form').contains(document.activeElement)) {
          trigger.classList.remove('search-expanded');
        }
      }, 150);
    });
    // Skip to search a11y link.
    $('.skip-link-search').click(function (e) {
      $('#search-block-form').submit();
      e.preventDefault();
    });
  });
})(jQuery);
;

}
/*
     FILE ARCHIVED ON 09:50:33 Apr 10, 2018 AND RETRIEVED FROM THE
     INTERNET ARCHIVE ON 13:05:06 Jan 15, 2026.
     JAVASCRIPT APPENDED BY WAYBACK MACHINE, COPYRIGHT INTERNET ARCHIVE.

     ALL OTHER CONTENT MAY ALSO BE PROTECTED BY COPYRIGHT (17 U.S.C.
     SECTION 108(a)(3)).
*/
/*
playback timings (ms):
  captures_list: 0.76
  exclusion.robots: 0.07
  exclusion.robots.policy: 0.056
  esindex: 0.013
  cdx.remote: 63.824
  LoadShardBlock: 464.438 (3)
  PetaboxLoader3.resolve: 352.608 (4)
  PetaboxLoader3.datanode: 292.153 (4)
  load_resource: 209.631
*/