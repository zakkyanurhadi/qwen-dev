from django.contrib import messages
from django.http import HttpResponseRedirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from panel_admin.forms import BannerForm
from panel_admin.models import Banner
from panel_admin.permissions import AdminRequiredMixin


class BannerListView(AdminRequiredMixin, ListView):
	template_name = "dashboard/admin/banner-list.html"
	model = Banner
	context_object_name = "banners"
	paginate_by = 20

	def get_queryset(self):
		return Banner.objects.select_related("created_by").order_by("order", "-created_at")

	def get_context_data(self, **kwargs):
		context = super().get_context_data(**kwargs)
		context["page_title"] = "Kelola Konten"
		context["banner_form"] = kwargs.get("banner_form", BannerForm())
		context["open_create_modal"] = kwargs.get("open_create_modal", False)
		context["total_banners"] = Banner.objects.count()
		context["active_banners"] = Banner.objects.filter(is_active=True).count()
		return context

	def post(self, request, *args, **kwargs):
		form = BannerForm(request.POST, request.FILES)
		if form.is_valid():
			banner = form.save(commit=False)
			banner.created_by = request.user
			banner.save()
			form.save_m2m()
			messages.success(request, "Banner berhasil ditambahkan.")
			return HttpResponseRedirect(reverse_lazy("panel_admin:content_list"))

		self.object_list = self.get_queryset()
		context = self.get_context_data(
			banner_form=form,
			open_create_modal=True,
		)
		return self.render_to_response(context)


class BannerCreateView(AdminRequiredMixin, CreateView):
	model = Banner
	form_class = BannerForm
	template_name = "dashboard/admin/banner-create.html"

	def get_success_url(self):
		messages.success(self.request, "Banner berhasil ditambahkan.")
		return reverse_lazy("panel_admin:content_list")

	def form_valid(self, form):
		self.object = form.save(commit=False)
		self.object.created_by = self.request.user
		self.object.save()
		form.save_m2m()
		return HttpResponseRedirect(self.get_success_url())

	def get_context_data(self, **kwargs):
		context = super().get_context_data(**kwargs)
		context["page_title"] = "Kelola Konten"
		return context


class BannerUpdateView(AdminRequiredMixin, UpdateView):
	model = Banner
	form_class = BannerForm
	template_name = "dashboard/admin/banner-edit.html"

	def get_success_url(self):
		messages.success(self.request, "Banner berhasil diperbarui.")
		return reverse_lazy("panel_admin:content_list")

	def form_valid(self, form):
		self.object = form.save(commit=False)
		if not self.request.FILES.get("image") and self.get_object().image:
			self.object.image = self.get_object().image
		self.object.save()
		form.save_m2m()
		return HttpResponseRedirect(self.get_success_url())

	def get_context_data(self, **kwargs):
		context = super().get_context_data(**kwargs)
		context["page_title"] = "Kelola Konten"
		return context


class BannerDeleteView(AdminRequiredMixin, DeleteView):
	model = Banner
	template_name = "dashboard/admin/banner-detail.html"

	def get_success_url(self):
		messages.success(self.request, "Banner berhasil dihapus.")
		return reverse_lazy("panel_admin:content_list")

	def post(self, request, *args, **kwargs):
		self.object = self.get_object()
		self.object.delete()
		return HttpResponseRedirect(self.get_success_url())

	def get_context_data(self, **kwargs):
		context = super().get_context_data(**kwargs)
		context["page_title"] = "Kelola Konten"
		return context