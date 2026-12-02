program intr
  implicit none
  real, parameter :: pi = 3.14159265
  real :: x, y, r

  write(*,*) 'Digite x e y:'
  read(*,*) x, y

  r = sqrt(x) + abs(y) + sin(pi) + cos(0.0)
  write(*,'(A,F12.6)') 'soma = ', r
  write(*,'(A,F12.6)') 'mod  = ', mod(x, y)
  write(*,'(A,F12.6)') 'max  = ', max(x, y)
  write(*,'(A,I6)')     'int  = ', int(x)
end program intr
