<header id="navbar-wrapper" class="fixed top-0 w-full border-b border-slate-300/20 py-4 lg:py-6 z-40">
      <div class="w-full max-w-none flex flex-col gap-4 lg:gap-6 px-55">
        <!-- Main Navbar Row -->
        <div class="navbar-main flex items-center justify-between gap-3 lg:gap-6 w-full">
          <!-- Logo -->
          <a href="index.html" class="shrink-0 hidden md:flex items-center">
            <img src="./assets/images/logos/logokopmas.png" alt="Kopmas Shop" class="logo h-10 lg:h-12 w-auto">
          </a>

          <!-- Search Bar Button -->
          <a href="cari.html" class="search-input flex flex-1 max-w-2xl md:max-w-2xl items-center h-10 lg:h-12 rounded-2xl px-3 md:px-4 gap-2 hover:shadow-md hover:border-blue-600 transition" style="background: #fff; border: 1.5px solid #2065fc">
            <span class="flex h-7 w-7 md:h-8 md:w-8 items-center justify-center rounded-full text-white shrink-0" style="background: #2065fc">
              <i class="fas fa-search text-[11px] md:text-xs"></i>
            </span>
            <span class="appearance-none w-full placeholder:text-slate-400 text-xs md:text-sm font-medium text-slate-400">
              Cari...
            </span>
          </a>

          <!-- Right Icons & Actions -->
          <div class="flex items-center gap-2 lg:gap-4 shrink-0">
            <!-- Cart -->
            <a href="halaman_cart.html" class="relative flex size-10 md:size-11 rounded-full items-center justify-center glass-btn hover:bg-slate-100/50 transition">
              <i class="fas fa-shopping-cart text-slate-600 text-base md:text-lg"></i>
              <span class="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-red-500 text-white text-[10px] leading-[18px] text-center font-bold">2</span>
            </a>
            <!-- Notification -->
            <button type="button" class="hidden lg:flex size-11 rounded-full items-center justify-center glass-btn hover:bg-slate-100/50 transition relative">
              <i class="fas fa-bell text-slate-600"></i>
            </button>

            <!-- Profile Icon (Mobile) / Sign In Button (Tablet+) -->
            <div class="md:hidden relative flex size-10 rounded-full items-center justify-center glass-btn hover:bg-slate-100/50 transition cursor-pointer">
              <i class="fas fa-bell text-slate-600 text-base"></i>
            </div>

            <!-- Sign In Button Desktop -->
            <a href="login.html" class="hidden md:flex gap-2 items-center justify-center px-4 lg:px-6 py-2 lg:py-3 bg-blue-600 hover:bg-blue-700 rounded-lg md:rounded-xl text-white text-xs md:text-sm font-semibold transition">
              <i class="fas fa-user text-sm"></i>
              <span class="hidden lg:inline">Masuk / Daftar</span>
            </a>
          </div>
        </div>

      </div>
    </header>