return {
	"noatdk/kensaku.nvim",
	dependencies = { "delphinus/luamigemo" },
	config = function()
		require("kensaku").setup()
	end,
	lazy = false,
}
