program exemplo
  implicit none
  integer :: i, n, soma
  real :: media

  write(*,*) 'Digite um inteiro n:'
  read(*,*) n

  soma = 0
  do i = 1, n
    soma = soma + i
  end do

  media = real(soma) / n

  if (soma > 10) then
    write(*,*) 'Soma maior que 10'
  else
    write(*,*) 'Soma pequena'
  end if

  write(*,'(A,I6,A,F8.2)') 'Soma = ', soma, '  Media = ', media
end program exemplo
