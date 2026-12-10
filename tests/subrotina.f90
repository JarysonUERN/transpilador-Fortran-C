program subrotina
  implicit none
  real :: a, b, m
  a = 3.0
  b = 4.0
  call media(a, b, m)
  write(*,'(A,F10.4)') 'media = ', m
contains
  subroutine media(x, y, r)
    implicit none
    real :: x, y, r
    r = (x + y) / 2.0
  end subroutine media
end program subrotina
