module.exports = function(eleventyConfig) {
  // Copy static assets to output
  // Version d'asset (cache-busting) : change à chaque build -> force le rafraîchissement CSS/JS
  eleventyConfig.addGlobalData("assetVersion", String(Date.now()));

  eleventyConfig.addPassthroughCopy("src/assets");
  eleventyConfig.addPassthroughCopy("src/robots.txt");
  eleventyConfig.addPassthroughCopy("src/sitemap.xml");

  return {
    dir: {
      input: "src",
      output: "_site",
      includes: "_includes",
      layouts: "_includes/layouts"
    },
    templateFormats: ["njk", "html", "md"],
    htmlTemplateEngine: "njk",
    markdownTemplateEngine: "njk"
  };
};
