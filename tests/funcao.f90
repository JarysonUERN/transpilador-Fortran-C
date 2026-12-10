program funcao
  implicit none
  integer :: a, b
  a = 5
  b = 7
  write(*,'(A,I6)') 'soma = ', soma(a, b)
  write(*,'(A,I6)') 'soma nomeada = ', soma(y=b, x=a)
contains
  integer function soma(x, y)
    implicit none
    integer :: x, y
    soma = x + y
  end function soma
end program funcao
